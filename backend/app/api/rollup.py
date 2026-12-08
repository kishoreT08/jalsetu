"""
Multi-Panchayat Roll-Up API Router (Phase M2).

Strict Enforcement:
1. Only Block Officer, District Officer, State Admin, Super Admin, and System Admin may access.
2. All queries are strictly constrained to the authenticated user's hierarchy scope
   (resolved server-side via JWT / User record).
3. Zero household-level PII is ever returned from any roll-up endpoint.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.tenant import resolve_user_scope
from app.models.models import User, UserRole
from app.services.rollup_export_service import generate_rollup_excel, generate_rollup_pdf
from app.services.rollup_service import (
    query_scoped_rollup_dashboard,
    query_scoped_trends,
    recompute_hierarchy_summary,
    refresh_all_rollup_summaries,
)

router = APIRouter()

ROLLUP_ROLES = [
    UserRole.BLOCK_OFFICER.value,
    UserRole.DISTRICT_OFFICER.value,
    UserRole.STATE_ADMIN.value,
    UserRole.SUPER_ADMIN.value,
    UserRole.ADMIN.value,
]


@router.get("/dashboard")
def get_rollup_dashboard(
    target_level: Optional[str] = Query(None, description="Optional child drill-down level: block, district, state, global"),
    target_id: Optional[int] = Query(None, description="Optional child hierarchy ID inside caller scope"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    search: Optional[str] = Query(None),
    filter_status: str = Query("all", description="all | priority_a_mandatory | stale | no_data | reporting"),
    sort_by: str = Query("score_desc", description="score_desc | score_asc | completeness_desc | priority_a_desc | name_asc"),
    stale_days: Optional[int] = Query(None, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLLUP_ROLES)),
):
    """Returns scoped Theme 4 roll-up KPIs, child units, weakest indicators, and paginated GP heatmap matrix."""
    scope = resolve_user_scope(db, current_user)
    return query_scoped_rollup_dashboard(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        target_level=target_level,
        target_id=target_id,
        page=page,
        page_size=page_size,
        search=search,
        filter_status=filter_status,
        sort_by=sort_by,
        stale_days=stale_days,
    )


@router.get("/trends")
def get_rollup_trends(
    target_level: Optional[str] = Query(None),
    target_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLLUP_ROLES)),
):
    """Returns historical monthly Theme 4 trend series averaged across reporting GPs in scope."""
    scope = resolve_user_scope(db, current_user)
    return query_scoped_trends(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        target_level=target_level,
        target_id=target_id,
    )


@router.post("/refresh")
def trigger_rollup_refresh(
    stale_days: Optional[int] = Query(None, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLLUP_ROLES)),
):
    """Recomputes precomputed Theme 4 summary tables (scoped for Block/District/State or full for Admin/Super Admin)."""
    scope = resolve_user_scope(db, current_user)
    if scope["scope_level"] == "global":
        result = refresh_all_rollup_summaries(db, stale_days=stale_days)
        return {"status": "refreshed", **result}

    if not scope["scope_id"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Caller has no valid scope_id.")

    row = recompute_hierarchy_summary(db, scope["scope_level"], scope["scope_id"], stale_days=stale_days)
    return {
        "status": "refreshed",
        "scope_level": scope["scope_level"],
        "scope_id": scope["scope_id"],
        "total_gps": row.total_gps if row else 0,
        "computed_at": row.computed_at.isoformat() if (row and row.computed_at) else None,
    }


@router.get("/export/excel")
def download_rollup_excel(
    target_level: Optional[str] = Query(None),
    target_id: Optional[int] = Query(None),
    filter_status: str = Query("all"),
    stale_days: Optional[int] = Query(None, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLLUP_ROLES)),
):
    """Downloads Excel workbook (.xlsx) of the scoped multi-panchayat roll-up (zero PII)."""
    scope = resolve_user_scope(db, current_user)
    buf = generate_rollup_excel(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        target_level=target_level,
        target_id=target_id,
        filter_status=filter_status,
        stale_days=stale_days,
    )
    eff = target_level or scope["scope_level"]
    filename = f"JalSetu_Theme4_Rollup_{eff}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export/pdf")
def download_rollup_pdf(
    target_level: Optional[str] = Query(None),
    target_id: Optional[int] = Query(None),
    filter_status: str = Query("all"),
    stale_days: Optional[int] = Query(None, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(ROLLUP_ROLES)),
):
    """Downloads formatted PDF summary report of the scoped multi-panchayat roll-up (zero PII)."""
    scope = resolve_user_scope(db, current_user)
    buf = generate_rollup_pdf(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        target_level=target_level,
        target_id=target_id,
        filter_status=filter_status,
        stale_days=stale_days,
    )
    eff = target_level or scope["scope_level"]
    filename = f"JalSetu_Theme4_Rollup_{eff}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
