from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token, decode_token
from app.models.models import GramPanchayat, User, UserGPAccess, UserRole
from app.schemas.schemas import GramPanchayatResponse, UserLogin, UserCreate, UserResponse, Token
from app.api.deps import get_current_user, oauth2_scheme
from app.core.tenant import resolve_user_allowed_gp_ids, resolve_user_scope

router = APIRouter()


class SwitchGPRequest(BaseModel):
    gp_id: Optional[int] = None
    lgd_code: Optional[str] = None


def _get_allowed_gps_for_user(db: Session, user: User, limit: Optional[int] = None) -> List[GramPanchayat]:
    ids = resolve_user_allowed_gp_ids(db, user)
    if not ids:
        return []
    target_ids = ids[:limit] if (limit and len(ids) > limit) else ids
    rows = db.query(GramPanchayat).filter(GramPanchayat.id.in_(target_ids)).all()
    order_map = {gid: idx for idx, gid in enumerate(target_ids)}
    return sorted(rows, key=lambda g: order_map.get(g.id, 9999))


def _serialize_user_with_gps(db: Session, user: User, active_gp_id: Optional[int] = None) -> UserResponse:
    scope = resolve_user_scope(db, user)
    # Cap allowed_gps list in login/me payload for oversight roles managing hundreds of GPs
    cap = 20 if scope["scope_level"] != "gp" else None
    gps = _get_allowed_gps_for_user(db, user, limit=cap)
    target_gp_id = active_gp_id or user.gp_id or (gps[0].id if gps else None)
    active = next((g for g in gps if g.id == target_gp_id), gps[0] if gps else None)
    if not active and target_gp_id:
        active = db.query(GramPanchayat).filter(GramPanchayat.id == target_gp_id).first()
    return UserResponse(
        id=user.id,
        gp_id=active.id if active else user.gp_id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role,
        scope_level=scope["scope_level"],
        scope_id=scope["scope_id"],
        ward_no=user.ward_no,
        is_active=user.is_active,
        active_gp=active,
        allowed_gps=gps,
    )


@router.post("/login", response_model=Token)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == login_data.username).first()
    if not user or not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account"
        )
    scope = resolve_user_scope(db, user)
    allowed = resolve_user_allowed_gp_ids(db, user)
    active_gp_id = allowed[0] if allowed else user.gp_id
    access_token = create_access_token(
        subject=user.username,
        role=user.role,
        gp_id=active_gp_id,
        scope_level=scope["scope_level"],
        scope_id=scope["scope_id"],
    )
    user_dto = _serialize_user_with_gps(db, user, active_gp_id)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_dto,
        "active_gp": user_dto.active_gp,
        "allowed_gps": user_dto.allowed_gps,
    }


@router.post("/register", response_model=UserResponse)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(
        (User.username == user_in.username) | (User.email == user_in.email)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered"
        )

    pilot_gp = db.query(GramPanchayat).filter(GramPanchayat.status == "approved").order_by(GramPanchayat.id.asc()).first()
    new_user = User(
        gp_id=pilot_gp.id if pilot_gp else 1,
        username=user_in.username,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        phone=user_in.phone,
        role=UserRole.RESIDENT.value,  # Always force lowest-privilege role on public self-registration
        ward_no=user_in.ward_no,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    if new_user.gp_id:
        db.add(UserGPAccess(user_id=new_user.id, gp_id=new_user.gp_id, is_default=True))
        db.commit()
    return _serialize_user_with_gps(db, new_user, new_user.gp_id)


@router.get("/me", response_model=UserResponse)
def get_me(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    payload = decode_token(token) if token else {}
    token_gp = (payload or {}).get("gp_id")
    return _serialize_user_with_gps(db, current_user, int(token_gp) if token_gp else None)


@router.get("/my-gps", response_model=List[GramPanchayatResponse])
def list_my_gps(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns all Gram Panchayats the authenticated user has authorized access to."""
    return _get_allowed_gps_for_user(db, current_user)


@router.post("/switch-gp", response_model=Token)
def switch_active_gp(
    payload: SwitchGPRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Switches the user's active GP scope ONLY if authorized in UserGPAccess, issuing a fresh GP-scoped JWT."""
    allowed = resolve_user_allowed_gp_ids(db, current_user)
    target_gp = None
    if payload.gp_id is not None:
        target_gp = db.query(GramPanchayat).filter(GramPanchayat.id == int(payload.gp_id)).first()
    elif payload.lgd_code:
        target_gp = db.query(GramPanchayat).filter(GramPanchayat.lgd_code == payload.lgd_code.strip()).first()

    if not target_gp:
        raise HTTPException(status_code=404, detail="Target Gram Panchayat not found.")
    if target_gp.id not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: you do not have access to this Gram Panchayat.",
        )
    if target_gp.status == "suspended" and current_user.role not in (UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value):
        raise HTTPException(status_code=403, detail="Target Gram Panchayat is suspended.")

    scope = resolve_user_scope(db, current_user)
    access_token = create_access_token(
        subject=current_user.username,
        role=current_user.role,
        gp_id=target_gp.id,
        scope_level=scope["scope_level"],
        scope_id=scope["scope_id"],
    )
    user_dto = _serialize_user_with_gps(db, current_user, target_gp.id)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_dto,
        "active_gp": user_dto.active_gp,
        "allowed_gps": user_dto.allowed_gps,
    }

@router.get("/demo-users")
def get_demo_users():
    """
    Convenience endpoint for UI quick role switching in the pilot demo.
    """
    return [
        {
            "role": "resident",
            "scope_level": "gp",
            "title": "Resident (Villager)",
            "username": "resident_karasangal",
            "password": "password123",
            "name": "K. Murugan",
            "description": "Public transparency portal, masked citizen privacy, voice assistant, grievance submission"
        },
        {
            "role": "field_worker",
            "scope_level": "gp",
            "title": "Field Worker (Jal Bandhu / Pump Operator)",
            "username": "worker_karasangal",
            "password": "password123",
            "name": "S. Selvam (Pump Operator)",
            "description": "Log FTK water tests, report leak repairs, asset inspections"
        },
        {
            "role": "panchayat_officer",
            "scope_level": "gp",
            "title": "Panchayat Officer (GP Secretary / President)",
            "username": "officer_karasangal",
            "password": "password123",
            "name": "R. Karpagam (GP Officer)",
            "description": "Verify metrics, unmasked household names, approve logs, Gram Sabha reports"
        },
        {
            "role": "admin",
            "scope_level": "global",
            "title": "System Admin (Platform Admin)",
            "username": "admin_karasangal",
            "password": "password123",
            "name": "System Admin (Kancheepuram)",
            "description": "Configure indicator weights, manage GPs & access, review audit trails"
        },
        {
            "role": "block_officer",
            "scope_level": "block",
            "title": "Block Officer (BDO — Kundrathur)",
            "username": "block_kundrathur",
            "password": "password123",
            "name": "M. Aravindhan (BDO, Kundrathur)",
            "description": "Read-only Block roll-up dashboard across Kundrathur GPs (no household PII)"
        },
        {
            "role": "district_officer",
            "scope_level": "district",
            "title": "District Officer (DRDA — Kancheepuram)",
            "username": "district_kancheepuram",
            "password": "password123",
            "name": "S. Kavitha (PD DRDA, Kancheepuram)",
            "description": "Read-only District roll-up across Blocks & GPs (no household PII)"
        },
        {
            "role": "state_admin",
            "scope_level": "state",
            "title": "State Admin (RD&PR — Tamil Nadu)",
            "username": "state_tamilnadu",
            "password": "password123",
            "name": "Directorate RD&PR (Tamil Nadu)",
            "description": "State-wide Theme 4 roll-up across Districts & Blocks (no household PII)"
        },
        {
            "role": "super_admin",
            "scope_level": "global",
            "title": "Super Admin (Global Oversight)",
            "username": "superadmin_jalsetu",
            "password": "password123",
            "name": "JalSetu Super Admin",
            "description": "Full platform governance, national roll-up dashboards & GP lifecycle"
        },
    ]
