import os
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.file_security import (
    resolve_gp_file_abs_path,
    safe_filename,
    sign_file_url,
    verify_signed_file_params,
    write_gp_file,
)
from app.models.models import Evidence, Indicator, User, UserRole, Task, StoredFile
from app.schemas.schemas import EvidenceCreate, EvidenceResponse
from app.api.deps import get_current_user_optional, require_roles
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404
)
from app.services.audit_service import log_audit_event

router = APIRouter()

ALLOWED_EVIDENCE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_EVIDENCE_UPLOAD_BYTES = 5 * 1024 * 1024

def evidence_to_response(e: Evidence, db: Session) -> EvidenceResponse:
    ind = db.query(Indicator).filter(Indicator.id == e.indicator_id).first() if e.indicator_id else None
    uploader = db.query(User).filter(User.id == e.uploaded_by_id).first() if e.uploaded_by_id else None
    verifier = db.query(User).filter(User.id == e.verified_by_id).first() if e.verified_by_id else None
    sf = db.query(StoredFile).filter(
        StoredFile.gp_id == e.gp_id,
        StoredFile.entity_type == "Evidence",
        StoredFile.entity_id == str(e.id),
    ).first()
    signed_url = sign_file_url(sf.file_key, e.gp_id) if sf else None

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
        signed_url=signed_url,
        storage_prefix=f"gp_{e.gp_id}/evidence/",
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
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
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

    items = query.order_by(Evidence.created_at.desc()).offset(skip).limit(limit).all()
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
        "storage_prefix": f"gp_{sf.gp_id}/evidence/",
        "storage_path": sf.storage_path,
        "file_url": sf.file_url,
        "signed_url": sign_file_url(sf.file_key, sf.gp_id),
        "content_type": sf.content_type,
        "size_bytes": sf.size_bytes,
    }


@router.get("/files/{file_key}/download")
def download_tenant_signed_file(
    file_key: str,
    gp_id: Optional[int] = Query(None),
    exp: Optional[int] = Query(None),
    sig: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Authorized & HMAC-signed per-GP file download endpoint.
    Rejects tampered/expired signatures and strictly blocks cross-tenant session access.
    """
    sf = db.query(StoredFile).filter(StoredFile.file_key == file_key).first()
    if not sf:
        raise HTTPException(status_code=404, detail="File not found.")

    # Never allow an authenticated session scoped to another GP to read this file
    if current_user is not None and tenant.gp_id != sf.gp_id:
        raise HTTPException(status_code=403, detail="Cross-tenant file access denied.")

    sig_valid = bool(
        gp_id is not None
        and exp is not None
        and sig
        and int(gp_id) == sf.gp_id
        and verify_signed_file_params(file_key, int(gp_id), int(exp), sig)
    )
    session_authorized = bool(current_user is not None and tenant.gp_id == sf.gp_id)

    if not sig_valid and not session_authorized:
        raise HTTPException(
            status_code=403,
            detail="Valid signed URL or authorized GP session is required to download this file.",
        )

    if sf.storage_path and sf.storage_path.startswith(f"gp_{sf.gp_id}/"):
        abs_path = resolve_gp_file_abs_path(sf.storage_path)
        if os.path.exists(abs_path):
            return FileResponse(
                path=abs_path,
                media_type=sf.content_type or "application/octet-stream",
                filename=os.path.basename(abs_path),
            )

    # Seeded placeholder metadata fallback
    return Response(
        content=json.dumps({
            "file_key": sf.file_key,
            "gp_id": sf.gp_id,
            "file_url": sf.file_url,
            "note": "Metadata-registered evidence blob in per-GP store.",
        }).encode("utf-8"),
        media_type="application/json",
    )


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

    rel_path, _ = write_gp_file(
        tenant.gp_id,
        "evidence",
        f"{file_key}_{payload.evidence_type}.json",
        json.dumps({
            "gp_id": tenant.gp_id,
            "evidence_id": new_evidence.id,
            "title": payload.title,
            "file_url": file_url,
        }).encode("utf-8"),
    )

    db.add(StoredFile(
        gp_id=tenant.gp_id,
        file_key=file_key,
        file_url=file_url,
        storage_path=rel_path,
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


@router.post("/upload", response_model=EvidenceResponse)
async def upload_evidence_binary(
    title: str = Form(...),
    indicator_code: str = Form(...),
    evidence_type: str = Form("photo"),
    task_id: Optional[int] = Form(None),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"])),
):
    """Uploads an actual evidence file into per-GP storage (`gp_<gp_id>/evidence/`) and returns a signed URL."""
    ind = db.query(Indicator).filter(Indicator.code == indicator_code.strip().upper()).first()
    if not ind:
        raise HTTPException(status_code=400, detail=f"Valid indicator_code is required (got '{indicator_code}').")

    if task_id is not None:
        get_scoped_or_404(db, Task, task_id, tenant.gp_id, label="Task")

    orig_name = safe_filename(file.filename or "proof.jpg")
    _, ext = os.path.splitext(orig_name.lower())
    if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Unsupported file type. Allowed: .jpg, .jpeg, .png, .webp, .pdf")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(content) > MAX_EVIDENCE_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 5 MB limit.")

    gp_prefix = (tenant.gp_code or "gp").lower()
    file_key = f"{gp_prefix}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
    rel_path, _ = write_gp_file(tenant.gp_id, "evidence", f"{file_key}_{orig_name}", content)
    signed = sign_file_url(file_key, tenant.gp_id)

    new_evidence = Evidence(
        gp_id=tenant.gp_id,
        indicator_id=ind.id,
        task_id=task_id,
        uploaded_by_id=current_user.id,
        verified_by_id=current_user.id if current_user.role in ["panchayat_officer", "admin"] else None,
        title=title.strip(),
        evidence_type=evidence_type,
        file_url=signed,
        file_size_kb=max(1, len(content) // 1024),
        latitude=latitude if latitude is not None else tenant.latitude,
        longitude=longitude if longitude is not None else tenant.longitude,
        verified_at=datetime.now(timezone.utc) if current_user.role in ["panchayat_officer", "admin"] else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(new_evidence)
    db.flush()

    db.add(StoredFile(
        gp_id=tenant.gp_id,
        file_key=file_key,
        file_url=signed,
        storage_path=rel_path,
        content_type=file.content_type or ("application/pdf" if ext == ".pdf" else "image/jpeg"),
        size_bytes=len(content),
        entity_type="Evidence",
        entity_id=str(new_evidence.id),
        uploaded_by_id=current_user.id,
    ))
    db.commit()
    db.refresh(new_evidence)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="UPLOAD_EVIDENCE_FILE",
        entity_type="Evidence",
        entity_id=str(new_evidence.id),
        new_values={"storage_path": rel_path, "size_bytes": len(content)},
        performed_by=current_user,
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
