import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.database import get_db, engine
from app.models.models import Complaint, User, UserRole
from app.schemas.schemas import (
    ComplaintCreate, ComplaintUpdate, ComplaintResponse,
    ComplaintClassifyRequest, ComplaintClassifyResponse
)
from app.api.deps import get_current_user_optional, require_roles, forbid_higher_role_household_pii
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404
)
from app.services.audit_service import log_audit_event
from app.services.complaint_classifier import classifier_service, CATEGORY_METADATA
from app.core.sanitization import sanitize_text, validate_coordinates, validate_phone

router = APIRouter()

# Safe auto-migration helper to ensure SQLite columns exist
def ensure_complaint_columns():
    with engine.connect() as conn:
        for col_name, col_type in [
            ("category", "VARCHAR(50) DEFAULT 'other'"),
            ("linked_indicator_code", "VARCHAR(20) DEFAULT 'IND_02'"),
            ("routed_to_name", "VARCHAR(100)"),
            ("routed_to_role", "VARCHAR(100)"),
            ("classifier_source", "VARCHAR(50) DEFAULT 'offline_keyword'"),
            ("classifier_confidence", "FLOAT DEFAULT 1.0"),
            ("detected_keywords", "VARCHAR(255)")
        ]:
            try:
                conn.execute(text(f"ALTER TABLE complaints ADD COLUMN {col_name} {col_type}"))
                conn.commit()
            except Exception:
                pass

try:
    ensure_complaint_columns()
except Exception:
    pass

def complaint_to_response(c: Complaint) -> ComplaintResponse:
    return ComplaintResponse(
        id=c.id,
        ticket_no=c.ticket_no,
        house_id_str=c.house_id_str,
        house_id=c.house_id_str,
        ward_no=c.ward_no,
        citizen_phone=c.citizen_phone,
        complaint_type=c.complaint_type,
        issue_type=c.complaint_type,
        category=c.category or c.complaint_type or "other",
        linked_indicator_code=c.linked_indicator_code or "IND_02",
        routed_to_name=c.routed_to_name,
        routed_to_role=c.routed_to_role,
        classifier_source=c.classifier_source or "offline_keyword",
        classifier_confidence=c.classifier_confidence or 1.0,
        detected_keywords=c.detected_keywords,
        description=c.description,
        audio_recording_url=c.audio_recording_url,
        audio_note=c.audio_recording_url,
        status=c.status,
        resolution_notes=c.resolution_notes,
        assigned_worker_id=c.assigned_worker_id,
        latitude=c.latitude,
        longitude=c.longitude,
        created_at=c.created_at,
        resolved_at=c.resolved_at
    )

@router.post("/classify", response_model=ComplaintClassifyResponse)
def classify_complaint_text(
    payload: ComplaintClassifyRequest
):
    """
    Live classification endpoint for citizen input (text or transcribed voice).
    Classifies into 6 categories:
    (water_supply, quality, leakage, pond_channel, billing, other),
    links to indicator (IND_02, IND_05, IND_04, IND_06, IND_10),
    and routes to the appropriate Panchayat Officer or Field Worker.
    Uses LLM or Bhashini behind service interface with offline keyword fallback.
    """
    if not payload.text or not payload.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    res = classifier_service.classify(payload.text, preferred_provider=payload.provider)
    return ComplaintClassifyResponse(
        category=res.category,
        confidence=res.confidence,
        linked_indicator_code=res.linked_indicator_code,
        linked_indicator_name=res.linked_indicator_name,
        routed_officer_name=res.routed_officer_name,
        routed_officer_role=res.routed_officer_role,
        assigned_worker_id=res.assigned_worker_id,
        source=res.source,
        explanation=res.explanation,
        detected_keywords=res.detected_keywords
    )

@router.get("", response_model=List[ComplaintResponse])
def get_grievances(
    status: Optional[str] = Query(None, description="Filter by status"),
    ward_no: Optional[int] = Query(None, description="Filter by ward"),
    category: Optional[str] = Query(None, description="Filter by category"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    """List grievances/complaints strictly within the active Gram Panchayat (blocked for higher oversight PII privacy)."""
    forbid_higher_role_household_pii(current_user)
    query = scoped_query(db, Complaint, tenant.gp_id)
    if status:
        query = query.filter(Complaint.status == status)
    if ward_no:
        query = query.filter(Complaint.ward_no == ward_no)
    if category:
        query = query.filter(Complaint.category == category)
    complaints = query.order_by(Complaint.created_at.desc()).offset(skip).limit(limit).all()
    return [complaint_to_response(c) for c in complaints]

@router.post("", response_model=ComplaintResponse)
def submit_grievance(
    payload: ComplaintCreate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Resident grievance submission strictly scoped to the active GP.
    """
    desc = sanitize_text(payload.description or "")
    if not desc:
        raise HTTPException(status_code=400, detail="Grievance description cannot be empty")

    ward = payload.ward_no
    if ward < 1 or ward > tenant.total_wards:
        raise HTTPException(
            status_code=400,
            detail=f"Ward number must be between 1 and {tenant.total_wards} for {tenant.gp_name}"
        )

    if payload.latitude is not None and payload.longitude is not None:
        if not validate_coordinates(payload.latitude, payload.longitude):
            raise HTTPException(status_code=400, detail="Coordinates outside valid geographic boundary")

    classification = classifier_service.classify(desc)

    category = payload.category or classification.category
    linked_indicator = classification.linked_indicator_code
    routed_name = classification.routed_officer_name
    routed_role = classification.routed_officer_role
    assigned_worker_id = classification.assigned_worker_id
    detected_kw = ", ".join(classification.detected_keywords) if classification.detected_keywords else None

    ticket_num = f"GRV-{tenant.gp_code}-{datetime.now().strftime('%Y%m')}-{uuid.uuid4().hex[:5].upper()}"
    new_c = Complaint(
        gp_id=tenant.gp_id,
        ticket_no=ticket_num,
        house_id_str=payload.get_house_id(),
        ward_no=payload.ward_no,
        citizen_phone=payload.citizen_phone,
        complaint_type=payload.get_complaint_type(),
        category=category,
        linked_indicator_code=linked_indicator,
        routed_to_name=routed_name,
        routed_to_role=routed_role,
        assigned_worker_id=assigned_worker_id,
        classifier_source=classification.source,
        classifier_confidence=classification.confidence,
        detected_keywords=detected_kw,
        description=desc,
        audio_recording_url=payload.get_audio_url(),
        status="pending",
        latitude=payload.latitude,
        longitude=payload.longitude
    )
    db.add(new_c)
    db.commit()
    db.refresh(new_c)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="SUBMIT_GRIEVANCE",
        entity_type="Complaint",
        entity_id=new_c.ticket_no,
        details={
            "category": new_c.category,
            "linked_indicator": new_c.linked_indicator_code,
            "routed_to": new_c.routed_to_name,
            "house_id": new_c.house_id_str
        },
        performed_by=current_user
    )

    return complaint_to_response(new_c)

@router.put("/{grievance_id}", response_model=ComplaintResponse)
def update_grievance(
    grievance_id: int,
    payload: ComplaintUpdate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([
        UserRole.FIELD_WORKER.value,
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]))
):
    c = get_scoped_or_404(db, Complaint, grievance_id, tenant.gp_id, label="Grievance")

    old_status = c.status
    c.status = payload.status
    if payload.resolution_notes:
        c.resolution_notes = payload.resolution_notes
    if payload.assigned_worker_id:
        c.assigned_worker_id = payload.assigned_worker_id
    if payload.status == "resolved" and not c.resolved_at:
        c.resolved_at = datetime.now(timezone.utc)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="UPDATE_GRIEVANCE",
        entity_type="Complaint",
        entity_id=c.ticket_no,
        details={"old_status": old_status, "new_status": c.status, "notes": payload.resolution_notes},
        performed_by=current_user
    )

    db.commit()
    db.refresh(c)
    return complaint_to_response(c)
