"""
Phase M3: Self-Service Gram Panchayat Registration, Block/District Approval,
LGD Directory Management, Phone OTP Stub, and Guided Onboarding Wizard API.
"""

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash
from app.core.tenant import TenantContext, require_authenticated_tenant, resolve_user_scope
from app.models.models import (
    Block,
    District,
    GPRegistrationRequest,
    GramPanchayat,
    Household,
    Indicator,
    IndicatorDataPoint,
    LgdDirectoryEntry,
    PublicBuilding,
    State,
    User,
    UserGPAccess,
    UserRole,
    WaterBody,
    WaterSource,
    WaterTariffConfig,
)
from app.services.audit_service import log_audit_event
from app.services.domain_actions import apply_indicator_update
from app.services.lgd_service import import_lgd_directory_from_bytes, search_lgd_directory
from app.services.otp_service import consume_verified_phone_token, create_otp_challenge, verify_otp_challenge
from app.services.rollup_service import refresh_gp_summary_and_ancestors

router = APIRouter()

GP_CODE_RE = re.compile(r"^[A-Z0-9]{2,12}$")


class OTPSendRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    purpose: str = Field(default="gp_registration")


class OTPVerifyRequest(BaseModel):
    phone: str = Field(..., min_length=10, max_length=20)
    otp_code: str = Field(..., min_length=4, max_length=10)
    challenge_id: Optional[int] = None
    purpose: str = Field(default="gp_registration")


class GPRegistrationPayload(BaseModel):
    gp_lgd_code: str = Field(..., min_length=2, max_length=30)
    gp_code: Optional[str] = Field(default=None, max_length=12)
    officer_name: str = Field(..., min_length=2, max_length=120)
    officer_email: str = Field(..., min_length=4, max_length=120)
    officer_phone: str = Field(..., min_length=10, max_length=20)
    verification_token: str = Field(..., min_length=8)
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)
    languages: List[str] = Field(default_factory=lambda: ["en", "ta"])
    total_wards: int = Field(default=6, ge=1, le=50)
    total_population: int = Field(default=0, ge=0)
    total_households: int = Field(default=0, ge=0)
    privacy_accepted: bool = Field(...)
    # Optional check: reject any attempt to send govt ID numbers
    aadhaar_number: Optional[str] = None
    govt_id_number: Optional[str] = None


class RegistrationDecisionPayload(BaseModel):
    action: str = Field(..., pattern="^(approve|reject|suspend)$")
    review_notes: Optional[str] = Field(default=None, max_length=500)


class WizardProfileWardsPayload(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    pincode: Optional[str] = Field(default=None, max_length=10)
    total_wards: int = Field(..., ge=1, le=50)
    total_population: int = Field(..., ge=0)
    total_households: int = Field(..., ge=0)
    latitude: Optional[float] = Field(default=None, ge=6.0, le=37.5)
    longitude: Optional[float] = Field(default=None, ge=68.0, le=97.5)
    languages: List[str] = Field(default_factory=lambda: ["en", "ta"])


class BaselineIndicatorItem(BaseModel):
    indicator_code: str
    numerator_value: Optional[float] = None
    denominator_value: Optional[float] = None
    boolean_value: Optional[bool] = None
    remarks: Optional[str] = None


class WizardBaselineIndicatorsPayload(BaseModel):
    items: List[BaselineIndicatorItem] = Field(..., min_length=1)


class WizardTariffPayload(BaseModel):
    tariff_name: str = Field(..., min_length=2, max_length=120)
    monthly_rate: float = Field(..., ge=0)
    commercial_rate: float = Field(default=150.0, ge=0)
    annual_supply_cost: float = Field(default=400000.0, ge=0)
    due_days: int = Field(default=15, ge=1, le=60)


class WizardInviteStaffPayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=4, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    role: str = Field(default="field_worker", pattern="^(field_worker|panchayat_officer|resident)$")
    ward_no: Optional[int] = Field(default=None, ge=1, le=50)
    password: str = Field(..., min_length=6, max_length=100)


def _serialize_reg_req(r: GPRegistrationRequest) -> Dict[str, Any]:
    return {
        "id": r.id,
        "gp_id": r.gp_id,
        "lgd_code": r.lgd_code,
        "gp_code": r.gp_code,
        "gp_name": r.gp_name,
        "state_lgd_code": r.state_lgd_code,
        "state_name": r.state_name,
        "district_lgd_code": r.district_lgd_code,
        "district_name": r.district_name,
        "block_lgd_code": r.block_lgd_code,
        "block_name": r.block_name,
        "officer_name": r.officer_name,
        "officer_email": r.officer_email,
        "officer_phone": r.officer_phone,
        "phone_verified": r.phone_verified,
        "languages": r.languages or ["en"],
        "status": r.status,
        "review_notes": r.review_notes,
        "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def _ensure_hierarchy_records(db: Session, entry: LgdDirectoryEntry) -> Block:
    st = db.query(State).filter(State.lgd_code == entry.state_lgd_code).first()
    if not st:
        st = State(lgd_code=entry.state_lgd_code, name=entry.state_name, status="approved")
        db.add(st)
        db.flush()

    dist = db.query(District).filter(District.lgd_code == entry.district_lgd_code).first()
    if not dist:
        dist = District(
            lgd_code=entry.district_lgd_code,
            state_id=st.id,
            name=entry.district_name,
            status="approved",
        )
        db.add(dist)
        db.flush()

    blk = db.query(Block).filter(Block.lgd_code == entry.block_lgd_code).first()
    if not blk:
        blk = Block(
            lgd_code=entry.block_lgd_code,
            district_id=dist.id,
            name=entry.block_name,
            status="approved",
        )
        db.add(blk)
        db.flush()
    return blk


@router.get("/lgd-directory")
def get_lgd_directory(
    q: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    only_unregistered: bool = Query(False),
    db: Session = Depends(get_db),
):
    """Searches official LGD directory catalog populated from CSV."""
    return search_lgd_directory(db, q=q, state_name=state, district_name=district, only_unregistered=only_unregistered)


@router.post("/lgd-directory/import")
async def reimport_lgd_directory(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "super_admin", "state_admin", "district_officer"])),
):
    """Allows Block/District/State/Platform admins to refresh or expand the official LGD directory CSV."""
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="LGD directory import requires a UTF-8 .csv file.")
    raw = await file.read()
    if len(raw) > settings.MAX_IMPORT_FILE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds maximum import size.")
    result = import_lgd_directory_from_bytes(db, raw)
    log_audit_event(
        db=db,
        action="IMPORT_LGD_DIRECTORY",
        entity_type="LgdDirectoryEntry",
        entity_id="ALL",
        new_values={"filename": file.filename, "inserted": result["inserted"], "updated": result["updated"]},
        performed_by=current_user,
    )
    db.commit()
    return result


@router.post("/otp/send")
def send_registration_otp(payload: OTPSendRequest, db: Session = Depends(get_db)):
    return create_otp_challenge(db, payload.phone, purpose=payload.purpose)


@router.post("/otp/verify")
def verify_registration_otp(payload: OTPVerifyRequest, db: Session = Depends(get_db)):
    return verify_otp_challenge(
        db=db,
        phone=payload.phone,
        otp_code=payload.otp_code,
        challenge_id=payload.challenge_id,
        purpose=payload.purpose,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_gram_panchayat(payload: GPRegistrationPayload, db: Session = Depends(get_db)):
    """
    Self-service GP registration from official LGD directory + verified phone OTP.
    Creates GP with status='pending' — blocked from production endpoints until approved.
    """
    if payload.aadhaar_number or payload.govt_id_number:
        raise HTTPException(status_code=400, detail="Privacy policy: Aadhaar or personal government ID numbers must not be submitted.")
    if not payload.privacy_accepted:
        raise HTTPException(status_code=400, detail="Please acknowledge the DPDP privacy notice to continue.")

    clean_phone = consume_verified_phone_token(db, payload.officer_phone, payload.verification_token)

    entry = db.query(LgdDirectoryEntry).filter(
        LgdDirectoryEntry.gp_lgd_code == payload.gp_lgd_code.strip(),
        LgdDirectoryEntry.is_active == True,
    ).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Selected LGD code was not found in the official GP directory.")

    if db.query(GramPanchayat).filter(GramPanchayat.lgd_code == entry.gp_lgd_code).first():
        raise HTTPException(status_code=400, detail="This Gram Panchayat has already registered or is pending review.")

    clean_code = (payload.gp_code or entry.suggested_gp_code).strip().upper()
    if not GP_CODE_RE.match(clean_code):
        raise HTTPException(status_code=400, detail="GP short code must be 2–12 uppercase letters/digits.")
    if db.query(GramPanchayat).filter(GramPanchayat.gp_code == clean_code).first():
        clean_code = f"{clean_code[:6]}{entry.gp_lgd_code[-3:]}"

    clean_uname = payload.username.strip()
    clean_email = payload.officer_email.strip().lower()
    if db.query(User).filter((User.username == clean_uname) | (User.email == clean_email)).first():
        raise HTTPException(status_code=400, detail="Username or officer email is already registered.")

    blk = _ensure_hierarchy_records(db, entry)

    gp = GramPanchayat(
        block_id=blk.id,
        name=entry.gp_name,
        lgd_code=entry.gp_lgd_code,
        gp_code=clean_code,
        block_name=entry.block_name,
        district_name=entry.district_name,
        state_name=entry.state_name,
        total_population=payload.total_population,
        total_households=payload.total_households,
        total_wards=payload.total_wards,
        languages=payload.languages or ["en", "ta"],
        status="pending",
    )
    db.add(gp)
    db.flush()

    user = User(
        gp_id=gp.id,
        scope_level="gp",
        scope_id=gp.id,
        username=clean_uname,
        email=clean_email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.officer_name.strip(),
        phone=clean_phone,
        role=UserRole.PANCHAYAT_OFFICER.value,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserGPAccess(user_id=user.id, gp_id=gp.id, is_default=True))

    reg_req = GPRegistrationRequest(
        lgd_code=entry.gp_lgd_code,
        gp_code=clean_code,
        gp_name=entry.gp_name,
        state_lgd_code=entry.state_lgd_code,
        state_name=entry.state_name,
        district_lgd_code=entry.district_lgd_code,
        district_name=entry.district_name,
        block_lgd_code=entry.block_lgd_code,
        block_name=entry.block_name,
        gp_id=gp.id,
        applicant_user_id=user.id,
        officer_name=payload.officer_name.strip(),
        officer_email=clean_email,
        officer_phone=clean_phone,
        phone_verified=True,
        privacy_notice_version=settings.PRIVACY_NOTICE_VERSION,
        languages=payload.languages or ["en", "ta"],
        status="pending",
    )
    db.add(reg_req)
    db.flush()

    log_audit_event(
        db=db,
        gp_id=gp.id,
        action="REGISTER_GP_REQUEST",
        entity_type="GPRegistrationRequest",
        entity_id=str(reg_req.id),
        new_values={
            "lgd_code": gp.lgd_code,
            "gp_name": gp.name,
            "officer_name": reg_req.officer_name,
            "phone_verified": True,
            "status": "pending",
        },
        performed_by=user,
    )
    db.commit()
    db.refresh(reg_req)

    token = create_access_token(
        subject=user.username,
        role=user.role,
        gp_id=gp.id,
        scope_level="gp",
        scope_id=gp.id,
    )
    return {
        "registration_id": reg_req.id,
        "gp_id": gp.id,
        "lgd_code": gp.lgd_code,
        "gp_code": gp.gp_code,
        "gp_name": gp.name,
        "status": gp.status,
        "access_token": token,
        "user": {
            "id": user.id,
            "gp_id": gp.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "phone": user.phone,
            "role": user.role,
            "scope_level": "gp",
            "scope_id": gp.id,
            "is_active": user.is_active,
            "active_gp": {
                "id": gp.id,
                "lgd_code": gp.lgd_code,
                "gp_code": gp.gp_code,
                "name": gp.name,
                "block_name": gp.block_name,
                "district_name": gp.district_name,
                "state_name": gp.state_name,
                "total_wards": gp.total_wards,
                "status": gp.status,
            },
            "allowed_gps": [
                {
                    "id": gp.id,
                    "lgd_code": gp.lgd_code,
                    "gp_code": gp.gp_code,
                    "name": gp.name,
                    "block_name": gp.block_name,
                    "district_name": gp.district_name,
                    "state_name": gp.state_name,
                    "total_wards": gp.total_wards,
                    "status": gp.status,
                }
            ],
        },
        "message": "Registration submitted. Pending Block or District Admin approval.",
    }


@router.get("/my-status")
def get_my_registration_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Permits pending/approved GP officers to check approval status cleanly."""
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == current_user.gp_id).first()
    req = (
        db.query(GPRegistrationRequest)
        .filter(GPRegistrationRequest.gp_id == current_user.gp_id)
        .order_by(GPRegistrationRequest.id.desc())
        .first()
    )
    return {
        "gp_id": gp.id if gp else None,
        "lgd_code": gp.lgd_code if gp else None,
        "gp_name": gp.name if gp else None,
        "gp_status": gp.status if gp else "unknown",
        "request": _serialize_reg_req(req) if req else None,
    }


def _scope_filter_requests(db: Session, caller: User, q):
    scope = resolve_user_scope(db, caller)
    s_level = scope["scope_level"]
    s_id = scope["scope_id"]
    if s_level == "global":
        return q
    if s_level == "block" and s_id:
        blk = db.query(Block).filter(Block.id == s_id).first()
        if not blk:
            return q.filter(False)
        return q.filter(GPRegistrationRequest.block_lgd_code == blk.lgd_code)
    if s_level == "district" and s_id:
        dist = db.query(District).filter(District.id == s_id).first()
        if not dist:
            return q.filter(False)
        return q.filter(GPRegistrationRequest.district_lgd_code == dist.lgd_code)
    if s_level == "state" and s_id:
        st = db.query(State).filter(State.id == s_id).first()
        if not st:
            return q.filter(False)
        return q.filter(GPRegistrationRequest.state_lgd_code == st.lgd_code)
    raise HTTPException(status_code=403, detail="Insufficient hierarchy scope to review GP registrations.")


@router.get("/requests")
def list_registration_requests(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["block_officer", "district_officer", "state_admin", "super_admin", "admin"])),
):
    """Lists GP registration requests strictly scoped to the caller's Block/District/State/Global jurisdiction."""
    q = _scope_filter_requests(db, current_user, db.query(GPRegistrationRequest))
    if status_filter and status_filter.strip():
        q = q.filter(GPRegistrationRequest.status == status_filter.strip().lower())
    rows = q.order_by(GPRegistrationRequest.id.desc()).all()
    return [_serialize_reg_req(r) for r in rows]


@router.post("/requests/{req_id}/decision")
def decide_registration_request(
    req_id: int,
    payload: RegistrationDecisionPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["block_officer", "district_officer", "state_admin", "super_admin", "admin"])),
):
    """Block/District/State/Platform admin approves, rejects, or suspends a GP registration (audited)."""
    req = db.query(GPRegistrationRequest).filter(GPRegistrationRequest.id == int(req_id)).first()
    if not req:
        raise HTTPException(status_code=404, detail="Registration request not found.")

    # Verify caller jurisdiction covers this GP request
    allowed_req = _scope_filter_requests(db, current_user, db.query(GPRegistrationRequest)).filter(
        GPRegistrationRequest.id == req.id
    ).first()
    if not allowed_req:
        raise HTTPException(status_code=403, detail="Forbidden: GP registration is outside your jurisdiction.")

    gp = db.query(GramPanchayat).filter(GramPanchayat.id == req.gp_id).first()
    if not gp:
        raise HTTPException(status_code=404, detail="Linked Gram Panchayat not found.")

    old_gp_status = gp.status
    old_req_status = req.status
    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)

    if payload.action == "approve":
        gp.status = "approved"
        req.status = "approved"
        audit_action = "APPROVE_GP_REGISTRATION"
    elif payload.action == "reject":
        gp.status = "suspended"
        req.status = "rejected"
        audit_action = "REJECT_GP_REGISTRATION"
    else:
        gp.status = "suspended"
        req.status = "suspended"
        audit_action = "SUSPEND_GP_REGISTRATION"

    req.reviewed_by_id = current_user.id
    req.review_notes = payload.review_notes
    req.reviewed_at = now_naive

    log_audit_event(
        db=db,
        gp_id=gp.id,
        action=audit_action,
        entity_type="GPRegistrationRequest",
        entity_id=str(req.id),
        old_values={"gp_status": old_gp_status, "request_status": old_req_status},
        new_values={"gp_status": gp.status, "request_status": req.status, "review_notes": payload.review_notes},
        performed_by=current_user,
    )
    db.commit()
    db.refresh(req)

    try:
        refresh_gp_summary_and_ancestors(db, gp.id)
    except Exception:
        pass

    return _serialize_reg_req(req)


# ==================== GUIDED ONBOARDING WIZARD (APPROVED GPs ONLY) ====================


@router.get("/wizard/status")
def get_onboarding_wizard_status(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    gp = tenant.gp
    hh_count = db.query(Household).filter(Household.gp_id == gp.id).count()
    ws_count = db.query(WaterSource).filter(WaterSource.gp_id == gp.id).count()
    wb_count = db.query(WaterBody).filter(WaterBody.gp_id == gp.id).count()
    bld_count = db.query(PublicBuilding).filter(PublicBuilding.gp_id == gp.id).count()
    ind_count = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp.id).count()
    tariff_exists = db.query(WaterTariffConfig).filter(WaterTariffConfig.gp_id == gp.id, WaterTariffConfig.is_active == True).first() is not None
    staff_count = db.query(User).filter(User.gp_id == gp.id).count()

    steps = {
        "profile": bool(gp.name and gp.lgd_code and gp.gp_code),
        "wards_population": bool((gp.total_wards or 0) > 0 and (gp.total_population or 0) > 0),
        "households": hh_count > 0,
        "water_assets": (ws_count + wb_count) > 0,
        "public_buildings": bld_count > 0,
        "baseline_indicators": ind_count > 0,
        "water_tariff": tariff_exists,
        "staff_invited": staff_count > 1,
    }
    completed = sum(1 for v in steps.values() if v)
    return {
        "gp": {
            "id": gp.id,
            "lgd_code": gp.lgd_code,
            "gp_code": gp.gp_code,
            "name": gp.name,
            "block_name": gp.block_name,
            "district_name": gp.district_name,
            "state_name": gp.state_name,
            "pincode": gp.pincode,
            "total_wards": gp.total_wards,
            "total_population": gp.total_population,
            "total_households": gp.total_households,
            "latitude": gp.latitude,
            "longitude": gp.longitude,
            "languages": gp.languages or ["en", "ta"],
            "status": gp.status,
        },
        "counts": {
            "households": hh_count,
            "water_sources": ws_count,
            "water_bodies": wb_count,
            "public_buildings": bld_count,
            "baseline_indicators": ind_count,
            "staff_users": staff_count,
        },
        "steps": steps,
        "completed_steps": completed,
        "total_steps": len(steps),
        "privacy_notice_version": settings.PRIVACY_NOTICE_VERSION,
    }


@router.put("/wizard/profile-wards")
def update_wizard_profile_and_wards(
    payload: WizardProfileWardsPayload,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    gp = tenant.gp
    before = {
        "name": gp.name,
        "total_wards": gp.total_wards,
        "total_population": gp.total_population,
        "total_households": gp.total_households,
    }
    if payload.name:
        gp.name = payload.name.strip()
    if payload.pincode is not None:
        gp.pincode = payload.pincode.strip()
    gp.total_wards = payload.total_wards
    gp.total_population = payload.total_population
    gp.total_households = payload.total_households
    if payload.latitude is not None:
        gp.latitude = payload.latitude
    if payload.longitude is not None:
        gp.longitude = payload.longitude
    if payload.languages:
        gp.languages = payload.languages

    log_audit_event(
        db=db,
        gp_id=gp.id,
        action="ONBOARDING_UPDATE_PROFILE_WARDS",
        entity_type="GramPanchayat",
        entity_id=str(gp.id),
        old_values=before,
        new_values={
            "name": gp.name,
            "total_wards": gp.total_wards,
            "total_population": gp.total_population,
            "total_households": gp.total_households,
        },
        performed_by=current_user,
    )
    db.commit()
    return {"status": "saved", "gp_id": gp.id, "total_wards": gp.total_wards, "total_population": gp.total_population}


@router.post("/wizard/baseline-indicators")
def save_wizard_baseline_indicators(
    payload: WizardBaselineIndicatorsPayload,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    saved = []
    for item in payload.items:
        ind = db.query(Indicator).filter(Indicator.code == item.indicator_code.strip().upper()).first()
        if not ind:
            raise HTTPException(status_code=404, detail=f"Indicator '{item.indicator_code}' not found.")
        dp = (
            db.query(IndicatorDataPoint)
            .filter(IndicatorDataPoint.gp_id == tenant.gp_id, IndicatorDataPoint.indicator_id == ind.id)
            .first()
        )
        if not dp:
            dp = IndicatorDataPoint(gp_id=tenant.gp_id, indicator_id=ind.id, recorded_by_id=current_user.id)
            db.add(dp)
            db.flush()
        res = apply_indicator_update(
            db=db,
            current_user=current_user,
            indicator_ref=ind.code,
            numerator_value=item.numerator_value,
            denominator_value=item.denominator_value,
            boolean_value=item.boolean_value,
            remarks=item.remarks or "Baseline onboarding value",
            metric_id=dp.id,
            gp_id=tenant.gp_id,
            audit_source="onboarding_wizard",
        )
        saved.append({"indicator_code": ind.code, "status": res["dp"].status, "achievement_percentage": res["achievement_percentage"]})

    return {"saved_count": len(saved), "items": saved}


@router.post("/wizard/tariff")
def save_wizard_water_tariff(
    payload: WizardTariffPayload,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    tariff = (
        db.query(WaterTariffConfig)
        .filter(WaterTariffConfig.gp_id == tenant.gp_id, WaterTariffConfig.is_active == True)
        .first()
    )
    if not tariff:
        tariff = WaterTariffConfig(
            gp_id=tenant.gp_id,
            tariff_name=payload.tariff_name.strip(),
            monthly_rate=payload.monthly_rate,
            commercial_rate=payload.commercial_rate,
            annual_supply_cost=payload.annual_supply_cost,
            due_days=payload.due_days,
            is_active=True,
        )
        db.add(tariff)
    else:
        tariff.tariff_name = payload.tariff_name.strip()
        tariff.monthly_rate = payload.monthly_rate
        tariff.commercial_rate = payload.commercial_rate
        tariff.annual_supply_cost = payload.annual_supply_cost
        tariff.due_days = payload.due_days

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="ONBOARDING_SET_TARIFF",
        entity_type="WaterTariffConfig",
        entity_id=str(tenant.gp_id),
        new_values={"monthly_rate": payload.monthly_rate, "tariff_name": payload.tariff_name},
        performed_by=current_user,
    )
    db.commit()
    return {"status": "saved", "monthly_rate": tariff.monthly_rate, "tariff_name": tariff.tariff_name}


@router.post("/wizard/invite-staff", status_code=status.HTTP_201_CREATED)
def invite_gp_staff(
    payload: WizardInviteStaffPayload,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    clean_uname = payload.username.strip()
    clean_email = payload.email.strip().lower()
    if db.query(User).filter((User.username == clean_uname) | (User.email == clean_email)).first():
        raise HTTPException(status_code=400, detail="Username or email already exists.")

    staff = User(
        gp_id=tenant.gp_id,
        scope_level="gp",
        scope_id=tenant.gp_id,
        username=clean_uname,
        email=clean_email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone,
        role=payload.role,
        ward_no=payload.ward_no,
        is_active=True,
    )
    db.add(staff)
    db.flush()
    db.add(UserGPAccess(user_id=staff.id, gp_id=tenant.gp_id, is_default=True))

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="INVITE_GP_STAFF",
        entity_type="User",
        entity_id=str(staff.id),
        new_values={"username": staff.username, "role": staff.role, "ward_no": staff.ward_no},
        performed_by=current_user,
    )
    db.commit()
    return {
        "id": staff.id,
        "username": staff.username,
        "full_name": staff.full_name,
        "role": staff.role,
        "ward_no": staff.ward_no,
        "gp_id": tenant.gp_id,
    }
