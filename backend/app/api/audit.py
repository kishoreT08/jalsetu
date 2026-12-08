import os
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, Query, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import AuditLog, User, UserRole
from app.schemas.schemas import AuditLogResponse
from app.api.deps import require_roles
from app.core.tenant import TenantContext, require_authenticated_tenant, scoped_query
from app.services.backup_service import (
    create_backup, list_backups, restore_backup, get_backup_directory
)

router = APIRouter()


class BackupCreateRequest(BaseModel):
    note: Optional[str] = "Manual administrative backup"


class RestoreRequest(BaseModel):
    filename: str


@router.get("", response_model=List[AuditLogResponse])
def get_audit_logs(
    action: Optional[str] = Query(None, description="Filter by action type"),
    entity_type: Optional[str] = Query(None, description="Filter by entity type"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value]))
):
    """
    Audit log inspector strictly scoped to the authenticated user's GP.
    Restricted to Panchayat Officer and Admin roles.
    """
    query = scoped_query(db, AuditLog, tenant.gp_id)
    if action:
        query = query.filter(AuditLog.action == action)
    if entity_type:
        query = query.filter(AuditLog.entity_type == entity_type)

    return query.order_by(AuditLog.timestamp.desc()).limit(limit).all()


@router.post("/backup", status_code=status.HTTP_201_CREATED)
def trigger_backup(
    payload: Optional[BackupCreateRequest] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN.value]))
):
    """
    Create a complete system snapshot and backup archive.
    Restricted strictly to Administrator role.
    """
    note = payload.note if payload else "Manual administrative backup"
    try:
        result = create_backup(db=db, user_id=current_user.id, note=note)
        return {
            "status": "SUCCESS",
            "message": "System backup created successfully",
            "data": result
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Backup generation failed: {str(e)}"
        )


@router.get("/backups")
def get_available_backups(
    current_user: User = Depends(require_roles([UserRole.ADMIN.value]))
):
    """
    List all available database snapshots and backup archives.
    Restricted strictly to Administrator role.
    """
    return {
        "status": "SUCCESS",
        "count": len(list_backups()),
        "backups": list_backups()
    }


@router.post("/restore")
def trigger_restore(
    payload: RestoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles([UserRole.ADMIN.value]))
):
    """
    Restore system data from a designated backup archive.
    Restricted strictly to Administrator role.
    """
    try:
        result = restore_backup(
            backup_filename=payload.filename,
            db=db,
            user_id=current_user.id
        )
        return result
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Backup archive '{payload.filename}' not found."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Restore failed: {str(e)}"
        )


@router.get("/backups/{filename}/download")
def download_backup_file(
    filename: str,
    current_user: User = Depends(require_roles([UserRole.ADMIN.value]))
):
    """
    Download a backup archive file securely.
    Restricted strictly to Administrator role.
    """
    bdir = get_backup_directory()
    filepath = os.path.join(bdir, filename)
    # Prevent path traversal
    if not os.path.abspath(filepath).startswith(bdir) or not os.path.exists(filepath):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup file not found")

    return FileResponse(
        path=filepath,
        filename=filename,
        media_type="application/zip"
    )
