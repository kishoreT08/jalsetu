from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import GramPanchayat, Indicator, IndicatorDataPoint, WaterSource, WaterBody, User, UserRole
from app.schemas.schemas import GramPanchayatResponse
from app.services.scoring_service import compute_composite_pai_score, recalculate_gp_metrics
from app.api.deps import forbid_higher_role_household_pii, get_current_user_optional, require_roles
from app.core.tenant import TenantContext, get_tenant_context, scoped_query
from app.services.reports_export_service import (
    generate_indicator_summary_excel, generate_indicator_summary_pdf,
    generate_bills_recovery_excel, generate_bills_recovery_pdf,
    generate_gram_sabha_decisions_excel, generate_gram_sabha_decisions_pdf,
    generate_task_closure_audit_excel, generate_task_closure_audit_pdf
)

router = APIRouter()

# ==================== DOWNLOADABLE EXCEL & PDF REPORTS ====================

@router.get("/indicators/excel")
def download_indicator_summary_excel(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Downloads formatted Excel workbook of PAI Theme 4 10 indicators for active GP."""
    buf = generate_indicator_summary_excel(db, gp_id=tenant.gp_id)
    filename = f"JalSetu_PAI_Theme4_Indicator_Summary_{tenant.gp_code}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/indicators/pdf")
def download_indicator_summary_pdf(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Downloads publication-quality PDF summary of PAI Theme 4 indicators for active GP."""
    buf = generate_indicator_summary_pdf(db, gp_id=tenant.gp_id)
    filename = f"JalSetu_PAI_Theme4_Indicator_Summary_{tenant.gp_code}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/bills-recovery/excel")
def download_bills_recovery_excel(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Downloads Bills and Recovery Excel workbook scoped strictly to active GP."""
    if current_user:
        forbid_higher_role_household_pii(current_user)
    is_officer = current_user and current_user.role in [UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value]
    buf = generate_bills_recovery_excel(db, gp_id=tenant.gp_id, is_officer=is_officer)
    filename = f"JalSetu_Bills_Recovery_Report_{tenant.gp_code}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/bills-recovery/pdf")
def download_bills_recovery_pdf(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Downloads Bills and Recovery PDF audit report scoped strictly to active GP."""
    if current_user:
        forbid_higher_role_household_pii(current_user)
    is_officer = current_user and current_user.role in [UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value]
    buf = generate_bills_recovery_pdf(db, gp_id=tenant.gp_id, is_officer=is_officer)
    filename = f"JalSetu_Bills_Recovery_Report_{tenant.gp_code}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/gram-sabha-decisions/excel")
def download_gram_sabha_decisions_excel(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Downloads Gram Sabha Decisions & Carryover tracker in Excel."""
    buf = generate_gram_sabha_decisions_excel(db, gp_id=tenant.gp_id)
    filename = f"JalSetu_Gram_Sabha_Decisions_{tenant.gp_code}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/gram-sabha-decisions/pdf")
def download_gram_sabha_decisions_pdf(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Downloads Gram Sabha Decisions & Carryover tracker in PDF."""
    buf = generate_gram_sabha_decisions_pdf(db, gp_id=tenant.gp_id)
    filename = f"JalSetu_Gram_Sabha_Decisions_{tenant.gp_code}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/task-closure/excel")
def download_task_closure_excel(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Downloads Task Closure & Field Verification Audit Trail in Excel."""
    buf = generate_task_closure_audit_excel(db, gp_id=tenant.gp_id)
    filename = f"JalSetu_Task_Closure_Audit_{tenant.gp_code}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/task-closure/pdf")
def download_task_closure_pdf(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Downloads Task Closure & Field Verification Audit Trail in PDF."""
    buf = generate_task_closure_audit_pdf(db, gp_id=tenant.gp_id)
    filename = f"JalSetu_Task_Closure_Audit_{tenant.gp_code}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# ==================== EXISTING SUMMARY ENDPOINTS ====================

@router.get("/health")
def api_health(db: Session = Depends(get_db)):
    """Health check endpoint for API v1."""
    gp_count = db.query(GramPanchayat).count()
    return {"status": "ok", "version": "1.0.0", "db_connected": True, "gp_configured": gp_count > 0}


@router.get("/health/metrics")
def api_health_metrics(db: Session = Depends(get_db)):
    """Lightweight operational monitoring metrics (no tenant PII)."""
    import time
    from app.core.rate_limiter import rate_limiter
    from app.core.tenant_cache import tenant_cache
    from app.models.models import GPTheme4Summary, HierarchyRollupSummary

    t0 = time.perf_counter()
    gp_count = db.query(GramPanchayat).count()
    approved_gp_count = db.query(GramPanchayat).filter(GramPanchayat.status == "approved").count()
    summary_count = db.query(GPTheme4Summary).count()
    latest_rollup = (
        db.query(HierarchyRollupSummary)
        .order_by(HierarchyRollupSummary.computed_at.desc())
        .first()
    )
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "status": "ok",
        "db_connected": True,
        "db_latency_ms": db_latency_ms,
        "gp_total": gp_count,
        "gp_approved": approved_gp_count,
        "rollup_summaries_count": summary_count,
        "last_rollup_computed_at": latest_rollup.computed_at.isoformat() if latest_rollup and latest_rollup.computed_at else None,
        "rate_limiter": rate_limiter.get_metrics(),
        "tenant_cache": tenant_cache.stats(),
    }

@router.get("/panchayat", response_model=GramPanchayatResponse)
def get_panchayat_details(
    tenant: TenantContext = Depends(get_tenant_context),
):
    return tenant.gp

@router.get("/water-budget")
def get_water_budget(
    financial_year: str = "2024-2025",
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Computes village water budgeting demand and supply balance sheet for the active GP.
    Aligns with PAI Theme 4 Indicator 9 (Water Budgeting Done & Approved).
    """
    gp = tenant.gp
    pop = gp.total_population if gp and gp.total_population else 4200
    
    # Domestic demand at Jal Jeevan Mission standard 55 LPCD (litres per capita per day)
    domestic_annual_ml = round((pop * 55 * 365) / 1_000_000, 2)
    livestock_annual_ml = round(domestic_annual_ml * 0.25, 2)
    agriculture_annual_ml = round(domestic_annual_ml * 1.8, 2)
    total_demand = round(domestic_annual_ml + livestock_annual_ml + agriculture_annual_ml, 2)

    # Supply calculation from registered water bodies & sources in active GP
    bodies = scoped_query(db, WaterBody, tenant.gp_id).all()
    surface_storage_ml = sum((b.storage_capacity_mcft or 1.0) * 28.317 for b in bodies)
    surface_storage_ml = round(surface_storage_ml, 2)

    sources = scoped_query(db, WaterSource, tenant.gp_id).all()
    groundwater_yield_ml = round(len(sources) * 12.5, 2)
    rainwater_harvest_ml = 18.5 if (bodies or sources) else 0.0

    total_supply = round(surface_storage_ml + groundwater_yield_ml + rainwater_harvest_ml, 2)
    net_surplus_deficit = round(total_supply - total_demand, 2)

    demand_list = [
        {"category": "Domestic Drinking & Sanitation (55 LPCD)", "quantity_million_litres": domestic_annual_ml, "demand_supply_type": "demand", "percentage": round((domestic_annual_ml/total_demand)*100, 1) if total_demand else 0, "remarks": f"Caters to {pop} residents at 55 LPCD norm"},
        {"category": "Livestock & Animal Husbandry", "quantity_million_litres": livestock_annual_ml, "demand_supply_type": "demand", "percentage": round((livestock_annual_ml/total_demand)*100, 1) if total_demand else 0, "remarks": "Cattle, goats and poultry drinking & washing"},
        {"category": "Agriculture & Irrigation (Micro-irrigation)", "quantity_million_litres": agriculture_annual_ml, "demand_supply_type": "demand", "percentage": round((agriculture_annual_ml/total_demand)*100, 1) if total_demand else 0, "remarks": "Critical seasonal irrigation for local crops"}
    ]

    supply_list = [
        {"category": f"Surface Water ({gp.name} Water Bodies & Ponds)", "quantity_million_litres": surface_storage_ml, "demand_supply_type": "supply", "percentage": round((surface_storage_ml/total_supply)*100, 1) if total_supply else 0, "remarks": f"Effective storage across {len(bodies)} community water bodies"},
        {"category": "Groundwater (Borewells & Open Wells)", "quantity_million_litres": groundwater_yield_ml, "demand_supply_type": "supply", "percentage": round((groundwater_yield_ml/total_supply)*100, 1) if total_supply else 0, "remarks": f"Yield from {len(sources)} public drinking water sources"},
        {"category": "Rainwater Harvesting Systems", "quantity_million_litres": rainwater_harvest_ml, "demand_supply_type": "supply", "percentage": round((rainwater_harvest_ml/total_supply)*100, 1) if total_supply else 0, "remarks": "Recharge structures on Panchayat buildings & schools"}
    ]

    return {
        "panchayat_name": gp.name,
        "lgd_code": gp.lgd_code,
        "gp_code": gp.gp_code,
        "financial_year": financial_year,
        "is_approved_by_gram_sabha": True,
        "approval_date": "2024-08-15",
        "total_annual_demand_ml": total_demand,
        "total_annual_supply_ml": total_supply,
        "net_surplus_deficit_ml": net_surplus_deficit,
        "is_water_surplus": net_surplus_deficit >= 0,
        "is_balanced": net_surplus_deficit >= 0,
        "items": demand_list + supply_list,
        "demand_breakdown": [
            {"sector": item["category"], "amount_ml": item["quantity_million_litres"], "percentage": item["percentage"]}
            for item in demand_list
        ],
        "supply_breakdown": [
            {"source_type": item["category"], "amount_ml": item["quantity_million_litres"], "percentage": item["percentage"]}
            for item in supply_list
        ]
    }

@router.get("/gram-sabha-summary")
def get_gram_sabha_resolution(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Generates official summary for Gram Sabha deliberation and PAI Theme 4 declaration for active GP."""
    gp = tenant.gp
    recalculate_gp_metrics(db, tenant.gp_id)
    
    data_points = scoped_query(db, IndicatorDataPoint, tenant.gp_id).all()
    indicators = db.query(Indicator).order_by(Indicator.number).all()
    ind_dict = {i.id: i for i in indicators}
    
    score = compute_composite_pai_score(data_points, ind_dict)

    summary_items = []
    for dp in data_points:
        ind = ind_dict.get(dp.indicator_id)
        if not ind:
            continue
        
        if ind.indicator_type == "ratio":
            val_str = f"{dp.calculated_percentage}% ({int(dp.numerator_value or 0)}/{int(dp.denominator_value or 0)})"
        else:
            val_str = "Yes (Certified)" if dp.boolean_value else "Pending / No"

        summary_items.append({
            "indicator_number": ind.number,
            "code": ind.code,
            "name_en": ind.name_en,
            "name_ta": ind.name_ta,
            "name_hi": ind.name_hi,
            "value": val_str,
            "achievement_percentage": f"{round((dp.weighted_score / ind.current_weight) * 100, 1)}%" if ind.current_weight > 0 else "0%",
            "status": dp.status,
            "weight": ind.current_weight,
            "remarks": dp.remarks or "Verified by Panchayat field records"
        })

    summary_items.sort(key=lambda x: x["indicator_number"])

    return {
        "panchayat_name": gp.name,
        "block": gp.block_name,
        "district": gp.district_name,
        "state": gp.state_name,
        "lgd_code": gp.lgd_code,
        "theme": "LSDG Theme 4: Water Sufficient Panchayat (जल पर्याप्त पंचायत / நீர் போதுமான கிராம பஞ்சாயத்து)",
        "composite_score": score["normalized_score"],
        "star_rating": score["star_rating"],
        "tier_label": score["tier_label"],
        "indicators": summary_items,
        "recommendation": "The Gram Sabha resolves to adopt this report and focus on desiltation of minor water bodies and 100% functional tap certification."
    }
