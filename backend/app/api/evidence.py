import os
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Evidence, Indicator, User, UserRole, Task
from app.schemas.schemas import EvidenceCreate, EvidenceResponse
from app.api.deps import get_current_user_optional, require_roles
from app.services.audit_service import log_audit_event

router = APIRouter()

def evidence_to_response(e: Evidence, db: Session) -> EvidenceResponse:
    ind = db.query(Indicator).filter(Indicator.id == e.indicator_id).first() if e.indicator_id else None
    uploader = db.query(User).filter(User.id == e.uploaded_by_id).first() if e.uploaded_by_id else None
    verifier = db.query(User).filter(User.id == e.verified_by_id).first() if e.verified_by_id else None

    return EvidenceResponse(
        id=e.id,
        gp_id=e.gp_id,
        indicator_id=e.indicator_id,
        indicator_code=ind.code if ind else None,
        indicator_name=ind.name_en if ind else None,
        task_id=e.task_id,
        title=e.title,
        evidence_type=e.evidence_type,
        file_url=e.file_url,
        file_size_kb=e.file_size_kb,
        latitude=e.latitude,
        longitude=e.longitude,
        uploaded_by_id=e.uploaded_by_id,
        uploaded_by_name=uploader.full_name if uploader else "Field Staff",
        verified_by_id=e.verified_by_id,
        verified_by_name=verifier.full_name if verifier else None,
        is_verified=e.verified_at is not None,
        verified_at=e.verified_at,
        created_at=e.created_at
    )

@router.get("", response_model=List[EvidenceResponse])
def get_all_evidence(
    indicator_code: Optional[str] = Query(None, description="Filter by indicator code, e.g. IND_03"),
    indicator_id: Optional[int] = Query(None, description="Filter by indicator ID"),
    db: Session = Depends(get_db)
):
    """List all geotagged evidence items linked to indicators."""
    query = db.query(Evidence)
    
    if indicator_code:
        ind = db.query(Indicator).filter(Indicator.code == indicator_code).first()
        if ind:
            query = query.filter(Evidence.indicator_id == ind.id)
        else:
            return []
    elif indicator_id:
        query = query.filter(Evidence.indicator_id == indicator_id)

    items = query.order_by(Evidence.created_at.desc()).all()
    return [evidence_to_response(e, db) for e in items]

@router.post("", response_model=EvidenceResponse)
def upload_evidence(
    payload: EvidenceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"]))
):
    """
    Upload geotagged photo or document evidence linked to a PAI Theme 4 indicator.
    Accepts GPS latitude, longitude, and timestamps.
    Allowed for Field Workers, Panchayat Officers, and Admins.
    Forbidden for Residents.
    """
    indicator_id = payload.indicator_id
    if not indicator_id and payload.indicator_code:
        ind = db.query(Indicator).filter(Indicator.code == payload.indicator_code).first()
        if ind:
            indicator_id = ind.id

    if not indicator_id:
        raise HTTPException(status_code=400, detail="Valid indicator_id or indicator_code is required")

    # If file_url not provided, generate a simulated upload URL
    file_url = payload.file_url or f"/evidence/karasangal_{datetime.now().strftime('%Y%m%d%H%M%S')}_{payload.evidence_type}.jpg"
    
    # Coordinates default to Karasangal GP if missing
    lat = payload.latitude if payload.latitude is not None else 12.9157
    lon = payload.longitude if payload.longitude is not None else 80.0463

    new_evidence = Evidence(
        gp_id=1,
        indicator_id=indicator_id,
        task_id=payload.task_id,
        uploaded_by_id=current_user.id,
        verified_by_id=current_user.id if current_user.role in ["panchayat_officer", "admin"] else None,
        title=payload.title,
        evidence_type=payload.evidence_type,
        file_url=file_url,
        file_size_kb=payload.file_size_kb or 640,
        latitude=lat,
        longitude=lon,
        verified_at=datetime.now(timezone.utc) if current_user.role in ["panchayat_officer", "admin"] else None,
        created_at=datetime.now(timezone.utc)
    )

    db.add(new_evidence)
    db.commit()
    db.refresh(new_evidence)

    log_audit_event(
        db=db,
        action="UPLOAD_EVIDENCE",
        entity_type="Evidence",
        entity_id=str(new_evidence.id),
        new_values={
            "title": new_evidence.title,
            "indicator_id": indicator_id,
            "evidence_type": new_evidence.evidence_type,
            "latitude": lat,
            "longitude": lon,
            "file_url": file_url
        },
        performed_by=current_user
    )

    return evidence_to_response(new_evidence, db)

@router.put("/{evidence_id}/verify", response_model=EvidenceResponse)
def verify_evidence(
    evidence_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"]))
):
    """Panchayat Officer and Admin verification of submitted evidence."""
    evidence = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(status_code=404, detail="Evidence item not found")

    evidence.verified_by_id = current_user.id
    evidence.verified_at = datetime.now(timezone.utc)

    log_audit_event(
        db=db,
        action="VERIFY_EVIDENCE",
        entity_type="Evidence",
        entity_id=str(evidence.id),
        new_values={"verified_by": current_user.full_name, "verified_at": str(evidence.verified_at)},
        performed_by=current_user
    )

    db.commit()
    db.refresh(evidence)
    return evidence_to_response(evidence, db)
