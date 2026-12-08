"""
Bulk Data Import & Template Download API (/api/v1/import/...).
Strictly tenant-isolated to the authenticated session's approved Gram Panchayat.
"""

from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.tenant import TenantContext, require_authenticated_tenant
from app.models.models import User
from app.services.import_service import (
    commit_import_batch,
    generate_import_template,
    list_import_batches,
    preview_bulk_import,
    rollback_import_batch,
)

router = APIRouter()


class CommitImportRequest(BaseModel):
    batch_id: int
    conflict_mode: Optional[str] = None  # skip | update


@router.get("/templates/{entity_type}")
def download_import_template(
    entity_type: str,
    file_format: str = Query("csv", alias="format", description="csv or xlsx"),
):
    """Downloads UTF-8 CSV or multi-sheet Excel (.xlsx) import template with instructions & example row."""
    buf, media_type, filename = generate_import_template(entity_type, file_format)
    return StreamingResponse(
        buf,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.post("/preview")
async def preview_import_upload(
    entity_type: str = Form(...),
    conflict_mode: str = Form("skip"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    """Dry-run validates an uploaded CSV/Excel file against active GP without writing domain records."""
    raw_bytes = await file.read()
    return preview_bulk_import(
        db=db,
        tenant=tenant,
        current_user=current_user,
        entity_type=entity_type,
        filename=file.filename or "upload.csv",
        raw_bytes=raw_bytes,
        conflict_mode=conflict_mode,
    )


@router.post("/commit")
def commit_import(
    payload: CommitImportRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    """Commits a validated zero-error dry-run batch with idempotent external_key handling and audit log."""
    return commit_import_batch(
        db=db,
        tenant=tenant,
        current_user=current_user,
        batch_id=payload.batch_id,
        conflict_mode=payload.conflict_mode,
    )


@router.get("/batches")
def get_import_history(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    """Lists bulk import history and quality reports strictly for the active GP."""
    return list_import_batches(db, tenant.gp_id)


@router.post("/batches/{batch_id}/rollback")
def rollback_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
):
    """Rolls back all inserts/updates executed by an import batch inside the active GP."""
    return rollback_import_batch(db, tenant, current_user, batch_id)
