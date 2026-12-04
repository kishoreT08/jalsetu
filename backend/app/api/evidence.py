import os
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Evidence, Indicator, User, UserRole, Task, StoredFile
from app.schemas.schemas import EvidenceCreate, EvidenceResponse
from app.api.deps import get_current_user_optional, require_roles
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404
)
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
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """List all geotagged evidence items linked to indicators strictly within active GP."""
    query = scoped_query(db, Evidence, tenant.gp_id)
    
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


@router.get("/files/{file_key}")
def get_tenant_file_metadata(
    file_key: str,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Tenant-protected file metadata/URL lookup; blocks cross-tenant file URL guessing."""
    sf = scoped_query(db, StoredFile, tenant.gp_id).filter(
        (StoredFile.file_key == file_key) | (StoredFile.file_url.ilike(f"%{file_key}%"))
    ).first()
    if not sf:
        raise HTTPException(status_code=404, detail="File not found in active Gram Panchayat.")
    return {
        "file_key": sf.file_key,
        "gp_id": sf.gp_id,
        "file_url": sf.file_url,
        "content_type": sf.content_type,
        "size_bytes": sf.size_bytes,
    }


@router.get("/{evidence_id}", response_model=EvidenceResponse)
def get_single_evidence(
    evidence_id: int,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Fetch single evidence record strictly within active GP."""
    ev = get_scoped_or_404(db, Evidence, evidence_id, tenant.gp_id, label="Evidence")
    return evidence_to_response(ev, db)

@router.post("", response_model=EvidenceResponse)
def upload_evidence(
    payload: EvidenceCreate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"]))
):
    """
    Upload geotagged photo or document evidence linked to a PAI Theme 4 indicator (tenant-scoped).
    """
    indicator_id = payload.indicator_id
    if not indicator_id and payload.indicator_code:
        ind = db.query(Indicator).filter(Indicator.code == payload.indicator_code).first()
        if ind:
            indicator_id = ind.id

    if not indicator_id:
        raise HTTPException(status_code=400, detail="Valid indicator_id or indicator_code is required")

    if payload.task_id is not None:
        get_scoped_or_404(db, Task, payload.task_id, tenant.gp_id, label="Task")

    gp_prefix = (tenant.gp_code or "gp").lower()
    file_key = f"{gp_prefix}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
    file_url = payload.file_url or f"/evidence/{file_key}_{payload.evidence_type}.jpg"
    
    lat = payload.latitude if payload.latitude is not None else tenant.latitude
    lon = payload.longitude if payload.longitude is not None else tenant.longitude

    new_evidence = Evidence(
        gp_id=tenant.gp_id,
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
    db.flush()

    db.add(StoredFile(
        gp_id=tenant.gp_id,
        file_key=file_key,
        file_url=file_url,
        storage_path=f"backend/static/evidence/{tenant.gp_code}/{file_key}",
        content_type="image/jpeg",
        size_bytes=(payload.file_size_kb or 640) * 1024,
        entity_type="Evidence",
        entity_id=str(new_evidence.id),
        uploaded_by_id=current_user.id,
    ))
    db.commit()
    db.refresh(new_evidence)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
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
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"]))
):
    """Panchayat Officer and Admin verification of submitted evidence within active GP."""
    evidence = get_scoped_or_404(db, Evidence, evidence_id, tenant.gp_id, label="Evidence")

    evidence.verified_by_id = current_user.id
    evidence.verified_at = datetime.now(timezone.utc)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="VERIFY_EVIDENCE",
        entity_type="Evidence",
        entity_id=str(evidence.id),
        new_values={"verified_by": current_user.full_name, "verified_at": str(evidence.verified_at)},
        performed_by=current_user
    )

    db.commit()
    db.refresh(evidence)
    return evidence_to_response(evidence, db)
