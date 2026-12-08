"""
Phase 9B AI Insights, Planners & Implementation Roadmap Endpoints:
- Indicator Advisor (+ "Create tasks from this plan" -> propose_create_task cards)
- Rainwater Harvesting Planner (per public building, rainfall & cost configs, water level trends)
- Water Budget Generator (Indicator 9: 12-month, 3 scenarios, PDF/Excel export, Officer approval + evidence gate)
- 90-Day Implementation Plan Generator (+ PDF export + propose tasks)
- Missing-Data Detector
"""

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.sanitization import sanitize_text
from app.core.tenant_cache import tenant_cache
from app.api.deps import get_current_user, require_roles
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404
)
from app.models.models import (
    User, UserRole, RainfallConfig, PublicBuilding, WaterBudgetApproval, Evidence
)
from app.services.audit_service import log_audit_event
from app.services.domain_actions import apply_indicator_update
from app.services.ai_tools import execute_ai_tool
from app.services.ai_provider import AIProviderUnavailableError, get_ai_provider
from app.services.insights_calculators import (
    detect_missing_data, build_indicator_advice, build_rwh_plan,
    build_water_budget_report, build_90_day_implementation_plan
)
from app.services.insights_export_service import (
    generate_water_budget_excel, generate_water_budget_pdf, generate_implementation_plan_pdf
)

router = APIRouter()


class RainfallUpdateRequest(BaseModel):
    normal_annual_rainfall_mm: float = Field(..., gt=0, le=10000)
    runoff_coefficient: Optional[float] = Field(None, gt=0, le=1.0)
    remarks: Optional[str] = None


class BuildingUpdateRequest(BaseModel):
    roof_area_sqm: Optional[float] = Field(None, gt=0, le=50000)
    roof_type: Optional[str] = None
    has_existing_rwh: Optional[bool] = None
    space_available_sqm: Optional[float] = Field(None, ge=0, le=50000)
    soil_note: Optional[str] = None


class WaterBudgetParamsRequest(BaseModel):
    financial_year: str = "2024-2025"
    population: Optional[int] = Field(None, gt=0)
    lpcd_norm: Optional[float] = Field(None, gt=0, le=300)
    annual_rainfall_mm: Optional[float] = Field(None, gt=0, le=10000)
    annual_source_yield_ml: Optional[float] = Field(None, ge=0)
    livestock_ml: Optional[float] = Field(None, ge=0)
    institutional_ml: Optional[float] = Field(None, ge=0)
    include_irrigation: bool = True
    irrigation_ml: Optional[float] = Field(None, ge=0)
    dry_year_rainfall_reduction_pct: Optional[float] = Field(None, ge=0, le=95)
    crisis_supply_disruption_pct: Optional[float] = Field(None, ge=0, le=95)


class WaterBudgetApproveRequest(BaseModel):
    financial_year: str = "2024-2025"
    evidence_id: Optional[int] = None
    remarks: Optional[str] = None


def _polish_summary_with_ai_if_configured(base_advice: Dict[str, Any]) -> Dict[str, Any]:
    """
    Uses Phase 9A AIProvider strictly for wording polish around pre-computed numbers.
    Falls back seamlessly to deterministic wording if AI_API_KEY is absent or unavailable.
    """
    provider = get_ai_provider()
    if not provider.is_configured():
        return {**base_advice, "ai_phrasing_used": False}

    sys_prompt = (
        "You summarize already-calculated JalSetu governance facts cleanly in 2 sentences. "
        "NEVER alter or invent any numbers. Keep the prefix 'AI suggestion, verify:'."
    )
    msg = [{"role": "user", "content": f"Summarize these verified facts without changing numbers:\n{json.dumps(base_advice)}"}]
    try:
        resp = provider.generate_response(messages=msg, tools=[], system_prompt=sys_prompt, max_tokens=220, timeout=10.0)
        if resp.text:
            base_advice["summary"] = resp.text if "verify" in resp.text.lower() else f"AI suggestion, verify: {resp.text}"
            base_advice["ai_phrasing_used"] = True
            return base_advice
    except AIProviderUnavailableError:
        pass
    return {**base_advice, "ai_phrasing_used": False}


@router.get("/missing-data")
def get_missing_data(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Lists missing roof areas, water levels, rainfall, or population inputs instead of guessing."""
    return detect_missing_data(db, gp_id=tenant.gp_id)


@router.get("/indicator-advisor/{indicator_ref}")
def get_indicator_advisor(
    indicator_ref: str,
    priority_a_max: float = Query(60.0, gt=0, le=100),
    priority_b_max: float = Query(85.0, gt=0, le=100),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Returns playbook-grounded indicator advice with deterministic gap tiers and tenant-scoped cache."""
    partition = tenant_cache.gp_partition(tenant.gp_id)
    cache_key = f"{indicator_ref}:{priority_a_max}:{priority_b_max}"
    cached = tenant_cache.get(partition, "indicator_advisor", cache_key)
    if cached is not None:
        return cached
    try:
        advice = build_indicator_advice(
            db, indicator_ref, gp_id=tenant.gp_id,
            priority_a_max=priority_a_max, priority_b_max=priority_b_max
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    result = _polish_summary_with_ai_if_configured(advice)
    tenant_cache.set(partition, "indicator_advisor", cache_key, result, ttl_seconds=120)
    return result


@router.post("/indicator-advisor/{indicator_ref}/propose-tasks")
def propose_tasks_from_indicator_plan(
    indicator_ref: str,
    request: Request,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value])),
):
    """
    'Create tasks from this plan' button backend scoped strictly to active GP.
    """
    try:
        advice = build_indicator_advice(db, indicator_ref, gp_id=tenant.gp_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    from datetime import date, timedelta
    proposals: List[Dict[str, Any]] = []
    for act in advice["actions"]:
        due_dt = (date.today() + timedelta(days=int(act["due_in_days"]))).isoformat()
        res = execute_ai_tool(
            db=db,
            tool_name="propose_create_task",
            tool_args={
                "title": act["title"],
                "indicator": advice["indicator_code"],
                "assignee_role": act["owner_role"],
                "due_date": due_dt,
            },
            current_user=current_user,
            gp_id=tenant.gp_id,
            original_message=f"Create tasks from indicator advisor plan for {advice['indicator_code']}",
            ip_address=request.client.host if request.client else None,
            proposed_actions_collector=proposals,
        )
        if res.get("error"):
            raise HTTPException(status_code=400, detail=res["error"])

    return {
        "indicator_code": advice["indicator_code"],
        "requires_confirmation": True,
        "proposed_tasks_count": len(proposals),
        "proposed_actions": proposals,
    }


@router.get("/rwh-planner")
def get_rwh_planner(
    annual_rainfall_mm: Optional[float] = Query(None, gt=0),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Rainwater harvesting planner scoped strictly to active GP."""
    return build_rwh_plan(db, gp_id=tenant.gp_id, annual_rainfall_override_mm=annual_rainfall_mm)


@router.put("/rwh-planner/rainfall")
def update_rainfall_config(
    payload: RainfallUpdateRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.FIELD_WORKER.value, UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value])),
):
    """Updates annual rainfall baseline (mm) for the active GP."""
    cfg = scoped_query(db, RainfallConfig, tenant.gp_id).first()
    if not cfg:
        cfg = RainfallConfig(gp_id=tenant.gp_id)
        db.add(cfg)
    cfg.normal_annual_rainfall_mm = payload.normal_annual_rainfall_mm
    if payload.runoff_coefficient is not None:
        cfg.runoff_coefficient = payload.runoff_coefficient
    if payload.remarks is not None:
        cfg.remarks = sanitize_text(payload.remarks)
    cfg.updated_by_id = current_user.id
    db.commit()
    db.refresh(cfg)
    return {"status": "updated", "normal_annual_rainfall_mm": cfg.normal_annual_rainfall_mm}


@router.put("/rwh-planner/buildings/{building_code}")
def update_public_building_rwh_inputs(
    building_code: str,
    payload: BuildingUpdateRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.FIELD_WORKER.value, UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value])),
):
    """Updates public building roof inputs strictly within active GP."""
    b = scoped_query(db, PublicBuilding, tenant.gp_id).filter(PublicBuilding.building_code == building_code).first()
    if not b:
        raise HTTPException(status_code=404, detail=f"Public building '{building_code}' not found in active GP.")
    if payload.roof_area_sqm is not None:
        b.roof_area_sqm = payload.roof_area_sqm
    if payload.roof_type is not None:
        b.roof_type = sanitize_text(payload.roof_type)
    if payload.has_existing_rwh is not None:
        b.has_existing_rwh = payload.has_existing_rwh
    if payload.space_available_sqm is not None:
        b.space_available_sqm = payload.space_available_sqm
    if payload.soil_note is not None:
        b.soil_note = sanitize_text(payload.soil_note)
    db.commit()
    db.refresh(b)
    return {"status": "updated", "building_code": b.building_code, "roof_area_sqm": b.roof_area_sqm}


@router.get("/water-budget-generator")
def get_water_budget_generator(
    financial_year: str = "2024-2025",
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Returns 12-month 3-scenario water budget strictly for active GP."""
    return build_water_budget_report(db, gp_id=tenant.gp_id, financial_year=financial_year)


@router.post("/water-budget-generator")
def simulate_water_budget_generator(
    payload: WaterBudgetParamsRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Runs custom parameter simulation across Normal, Dry Year, and Crisis scenarios."""
    return build_water_budget_report(
        db,
        gp_id=tenant.gp_id,
        financial_year=payload.financial_year,
        override_params=payload.model_dump(exclude_none=True),
    )


@router.post("/water-budget-generator/approve")
def approve_water_budget_and_update_ind09(
    payload: WaterBudgetApproveRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value])),
):
    """
    Enforces Phase 9B governance gate within active GP.
    """
    if not payload.evidence_id:
        raise HTTPException(
            status_code=400,
            detail="Evidence upload is required before approving the Water Budget and marking Indicator 9 achieved."
        )
    ev = get_scoped_or_404(db, Evidence, payload.evidence_id, tenant.gp_id, label="Evidence")

    approval = (
        scoped_query(db, WaterBudgetApproval, tenant.gp_id)
        .filter(WaterBudgetApproval.financial_year == payload.financial_year)
        .first()
    )
    if not approval:
        approval = WaterBudgetApproval(
            gp_id=tenant.gp_id,
            financial_year=payload.financial_year,
            population=tenant.gp.total_population or 4200,
        )
        db.add(approval)

    approval.is_approved_by_officer = True
    approval.approved_by_id = current_user.id
    approval.approved_at = datetime.now(timezone.utc)
    approval.evidence_id = ev.id
    approval.remarks = sanitize_text(payload.remarks or "Officer approved Water Budget with documentary evidence.")
    db.commit()

    # Apply Indicator 9 achievement via shared validated service
    ind_res = apply_indicator_update(
        db=db,
        current_user=current_user,
        indicator_ref="IND_09",
        boolean_value=True,
        remarks=f"Water Budget approved with Evidence #{ev.id}",
        gp_id=tenant.gp_id,
        audit_source="water_budget_approval",
    )

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="APPROVE_WATER_BUDGET",
        entity_type="WaterBudgetApproval",
        entity_id=str(approval.id),
        new_values={"financial_year": payload.financial_year, "evidence_id": ev.id, "ind_09_status": ind_res["dp"].status},
        performed_by=current_user,
    )

    return {
        "status": "approved",
        "evidence_id": ev.id,
        "ind_09_status": ind_res["dp"].status,
        "ind_09_achieved": True,
    }


@router.get("/water-budget-generator/excel")
def download_water_budget_excel(
    financial_year: str = "2024-2025",
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    report = build_water_budget_report(db, gp_id=tenant.gp_id, financial_year=financial_year)
    xlsx_bytes = generate_water_budget_excel(report)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Water_Budget_Scenarios_{tenant.gp_code}_{financial_year}.xlsx"'},
    )


@router.get("/water-budget-generator/pdf")
def download_water_budget_pdf(
    financial_year: str = "2024-2025",
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    report = build_water_budget_report(db, gp_id=tenant.gp_id, financial_year=financial_year)
    pdf_bytes = generate_water_budget_pdf(report)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Water_Budget_Scenarios_{tenant.gp_code}_{financial_year}.pdf"'},
    )


@router.get("/implementation-plan")
def get_implementation_plan(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Combines top gaps into a 90-day implementation plan strictly for active GP."""
    return build_90_day_implementation_plan(db, gp_id=tenant.gp_id)


@router.post("/implementation-plan/propose-tasks")
def propose_tasks_from_90_day_plan(
    request: Request,
    max_tasks: int = Query(5, ge=1, le=12),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles([UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value])),
):
    """Converts top milestones from the 90-day plan into confirmable propose_create_task actions."""
    plan = build_90_day_implementation_plan(db, gp_id=tenant.gp_id)
    proposals: List[Dict[str, Any]] = []
    for ms in plan["milestones"][:max_tasks]:
        execute_ai_tool(
            db=db,
            tool_name="propose_create_task",
            tool_args={
                "title": ms["title"],
                "indicator": ms["indicator_code"],
                "assignee_role": ms["owner_role"],
                "due_date": ms["due_date"],
            },
            current_user=current_user,
            gp_id=tenant.gp_id,
            original_message="Create tasks from 90-day implementation plan",
            ip_address=request.client.host if request.client else None,
            proposed_actions_collector=proposals,
        )
    return {
        "requires_confirmation": True,
        "proposed_tasks_count": len(proposals),
        "proposed_actions": proposals,
    }


@router.get("/implementation-plan/pdf")
def download_implementation_plan_pdf(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    plan = build_90_day_implementation_plan(db, gp_id=tenant.gp_id)
    pdf_bytes = generate_implementation_plan_pdf(plan)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="JalSetu_90_Day_Plan_{tenant.gp_code}.pdf"'},
    )
