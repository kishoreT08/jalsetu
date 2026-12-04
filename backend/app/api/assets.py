from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import WaterSource, WaterBody, User
from app.schemas.schemas import WaterSourceResponse, WaterBodyResponse
from app.api.deps import require_roles
from app.core.tenant import TenantContext, get_tenant_context, scoped_query
from app.services.audit_service import log_audit_event

router = APIRouter()

@router.get("/sources", response_model=List[WaterSourceResponse])
def get_water_sources(
    source_type: Optional[str] = Query(None),
    is_functional: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    query = scoped_query(db, WaterSource, tenant.gp_id)
    if source_type:
        query = query.filter(WaterSource.source_type == source_type)
    if is_functional is not None:
        query = query.filter(WaterSource.is_functional == is_functional)
    return query.order_by(WaterSource.ward_no, WaterSource.source_code).all()

@router.get("/bodies", response_model=List[WaterBodyResponse])
def get_water_bodies(
    body_type: Optional[str] = Query(None),
    is_desilted: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    query = scoped_query(db, WaterBody, tenant.gp_id)
    if body_type:
        query = query.filter(WaterBody.body_type == body_type)
    if is_desilted is not None:
        query = query.filter(WaterBody.is_desilted == is_desilted)
    return query.order_by(WaterBody.body_code).all()

@router.get("")
def get_all_assets_unified(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Unified endpoint for geospatial map displaying all water sources and water bodies in the active GP.
    """
    sources = scoped_query(db, WaterSource, tenant.gp_id).all()
    bodies = scoped_query(db, WaterBody, tenant.gp_id).all()

    results = []
    for s in sources:
        results.append({
            "id": s.id,
            "asset_code": s.source_code,
            "name": s.name,
            "asset_type": s.source_type,
            "ward_no": s.ward_no,
            "capacity_litres": s.capacity_litres,
            "is_functional": s.is_functional,
            "desilted_recently": False,
            "rwh_installed": False,
            "water_quality_status": "safe",
            "latitude": s.latitude,
            "longitude": s.longitude,
            "description": f"{s.name} ({s.source_type.replace('_', ' ').title()})"
        })

    for b in bodies:
        results.append({
            "id": 1000 + b.id,
            "asset_code": b.body_code,
            "name": b.name,
            "asset_type": "pond_waterbody",
            "ward_no": 1,
            "capacity_litres": (b.storage_capacity_mcft or 0) * 28316846.6, # Convert mcft to litres
            "is_functional": not b.needs_repair,
            "desilted_recently": b.is_desilted,
            "rwh_installed": False,
            "water_quality_status": "safe",
            "latitude": b.latitude,
            "longitude": b.longitude,
            "description": f"{b.name} - Traditional Water Body ({b.area_hectares} ha)"
        })

    return results
