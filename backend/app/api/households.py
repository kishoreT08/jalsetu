from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Household, User, UserRole, WaterSource
from app.schemas.schemas import HouseholdResponse, HouseholdCreate
from app.api.deps import get_current_user_optional, require_roles, forbid_higher_role_household_pii
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404, resolve_household_in_gp, generate_house_id
)
from app.services.audit_service import log_audit_event

router = APIRouter()

def mask_name(name: str) -> str:
    """Masks personal citizen names for public transparency (e.g., 'K. Murugan' -> 'K. M*****n')."""
    parts = name.split()
    masked_parts = []
    for part in parts:
        if len(part) <= 2:
            masked_parts.append(part[0] + "*")
        else:
            masked_parts.append(part[0] + "*" * (len(part) - 2) + part[-1])
    return " ".join(masked_parts)

@router.get("", response_model=List[HouseholdResponse])
def get_households(
    ward_no: Optional[int] = Query(None, description="Filter by Ward number"),
    search: Optional[str] = Query(None, description="Search by House ID"),
    skip: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Directory of households scoped strictly to the active Gram Panchayat.
    TRANSPARENCY & PRIVACY PRINCIPLE:
    - Resident & Public view: House IDs shown, resident names strictly masked.
    - Panchayat Officers & Admins: Full resident names visible for administrative verification.
    """
    forbid_higher_role_household_pii(current_user)
    query = scoped_query(db, Household, tenant.gp_id)
    if ward_no:
        query = query.filter(Household.ward_no == ward_no)
    if search:
        query = query.filter(
            (Household.house_id.ilike(f"%{search}%")) |
            (Household.legacy_house_id.ilike(f"%{search}%"))
        )

    households = query.order_by(Household.ward_no, Household.house_id).offset(skip).limit(limit).all()
    
    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]

    results = []
    for h in households:
        display_name = h.resident_name if can_view_names else mask_name(h.resident_name)
        source_name = h.water_source.name if h.water_source else None
        results.append(HouseholdResponse(
            id=h.id,
            house_id=h.house_id,
            resident_name=display_name,
            is_name_masked=not can_view_names,
            ward_no=h.ward_no,
            has_tap_connection=h.has_tap_connection,
            tap_functional=h.tap_functional,
            water_source_id=h.water_source_id,
            water_source_name=source_name,
            daily_supply_hours=h.daily_supply_hours,
            latitude=h.latitude,
            longitude=h.longitude
        ))
    return results

@router.get("/{house_id}", response_model=HouseholdResponse)
def get_household_by_id(
    house_id: str,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    forbid_higher_role_household_pii(current_user)
    h = resolve_household_in_gp(db, tenant.gp_id, house_id)
    if not h:
        raise HTTPException(status_code=404, detail=f"Household with ID {house_id} not found")
    
    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]

    display_name = h.resident_name if can_view_names else mask_name(h.resident_name)
    source_name = h.water_source.name if h.water_source else None
    return HouseholdResponse(
        id=h.id,
        house_id=h.house_id,
        resident_name=display_name,
        is_name_masked=not can_view_names,
        ward_no=h.ward_no,
        has_tap_connection=h.has_tap_connection,
        tap_functional=h.tap_functional,
        water_source_id=h.water_source_id,
        water_source_name=source_name,
        daily_supply_hours=h.daily_supply_hours,
        latitude=h.latitude,
        longitude=h.longitude
    )

@router.post("", response_model=HouseholdResponse)
def create_household(
    payload: HouseholdCreate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value]))
):
    if payload.ward_no < 1 or payload.ward_no > tenant.total_wards:
        raise HTTPException(
            status_code=400,
            detail=f"Ward number must be between 1 and {tenant.total_wards} for {tenant.gp_name}"
        )

    if payload.water_source_id is not None:
        get_scoped_or_404(db, WaterSource, payload.water_source_id, tenant.gp_id, label="WaterSource")

    house_id_val = (payload.house_id or "").strip().upper()
    if not house_id_val:
        ward_count = scoped_query(db, Household, tenant.gp_id).filter(Household.ward_no == payload.ward_no).count()
        house_id_val = generate_house_id(tenant.gp_code, payload.ward_no, ward_count + 1)
        while resolve_household_in_gp(db, tenant.gp_id, house_id_val):
            ward_count += 1
            house_id_val = generate_house_id(tenant.gp_code, payload.ward_no, ward_count + 1)

    existing = resolve_household_in_gp(db, tenant.gp_id, house_id_val)
    if existing:
        raise HTTPException(status_code=400, detail="Household ID already exists in this Gram Panchayat")

    new_h = Household(
        gp_id=tenant.gp_id,
        house_id=house_id_val,
        resident_name=payload.resident_name,
        ward_no=payload.ward_no,
        has_tap_connection=payload.has_tap_connection,
        tap_functional=payload.tap_functional,
        water_source_id=payload.water_source_id,
        daily_supply_hours=payload.daily_supply_hours,
        latitude=payload.latitude if payload.latitude is not None else tenant.latitude,
        longitude=payload.longitude if payload.longitude is not None else tenant.longitude
    )
    db.add(new_h)
    db.commit()
    db.refresh(new_h)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="CREATE_HOUSEHOLD",
        entity_type="Household",
        entity_id=new_h.house_id,
        details={"house_id": new_h.house_id, "ward": new_h.ward_no},
        performed_by=current_user
    )

    source_name = new_h.water_source.name if new_h.water_source else None
    return HouseholdResponse(
        id=new_h.id,
        house_id=new_h.house_id,
        resident_name=new_h.resident_name,
        is_name_masked=False,
        ward_no=new_h.ward_no,
        has_tap_connection=new_h.has_tap_connection,
        tap_functional=new_h.tap_functional,
        water_source_id=new_h.water_source_id,
        water_source_name=source_name,
        daily_supply_hours=new_h.daily_supply_hours,
        latitude=new_h.latitude,
        longitude=new_h.longitude
    )
