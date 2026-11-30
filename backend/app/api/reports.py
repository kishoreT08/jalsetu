from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import GramPanchayat, Indicator, IndicatorDataPoint, WaterSource, WaterBody, User, UserRole
from app.schemas.schemas import GramPanchayatResponse
from app.services.scoring_service import compute_composite_pai_score, recalculate_gp_metrics
from app.api.deps import get_current_user_optional, require_roles
from app.services.reports_export_service import (
    generate_indicator_summary_excel, generate_indicator_summary_pdf,
    generate_bills_recovery_excel, generate_bills_recovery_pdf,
    generate_gram_sabha_decisions_excel, generate_gram_sabha_decisions_pdf,
    generate_task_closure_audit_excel, generate_task_closure_audit_pdf
)

router = APIRouter()

# ==================== DOWNLOADABLE EXCEL & PDF REPORTS ====================

@router.get("/indicators/excel")
def download_indicator_summary_excel(gp_id: int = 1, db: Session = Depends(get_db)):
    """Downloads formatted Excel workbook of PAI Theme 4 10 indicators."""
    buf = generate_indicator_summary_excel(db, gp_id=gp_id)
    filename = f"JalSetu_PAI_Theme4_Indicator_Summary_{gp_id}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/indicators/pdf")
def download_indicator_summary_pdf(gp_id: int = 1, db: Session = Depends(get_db)):
    """Downloads publication-quality PDF summary of PAI Theme 4 indicators."""
    buf = generate_indicator_summary_pdf(db, gp_id=gp_id)
    filename = f"JalSetu_PAI_Theme4_Indicator_Summary_{gp_id}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/bills-recovery/excel")
def download_bills_recovery_excel(
    gp_id: int = 1,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Downloads Bills and Recovery Excel workbook. Masks names for public; full for officers."""
    is_officer = current_user and current_user.role in [UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value]
    buf = generate_bills_recovery_excel(db, gp_id=gp_id, is_officer=is_officer)
    filename = f"JalSetu_Bills_Recovery_Report_{gp_id}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/bills-recovery/pdf")
def download_bills_recovery_pdf(
    gp_id: int = 1,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Downloads Bills and Recovery PDF audit report."""
    is_officer = current_user and current_user.role in [UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value]
    buf = generate_bills_recovery_pdf(db, gp_id=gp_id, is_officer=is_officer)
    filename = f"JalSetu_Bills_Recovery_Report_{gp_id}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/gram-sabha-decisions/excel")
def download_gram_sabha_decisions_excel(gp_id: int = 1, db: Session = Depends(get_db)):
    """Downloads Gram Sabha Decisions & Carryover tracker in Excel."""
    buf = generate_gram_sabha_decisions_excel(db, gp_id=gp_id)
    filename = f"JalSetu_Gram_Sabha_Decisions_{gp_id}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/gram-sabha-decisions/pdf")
def download_gram_sabha_decisions_pdf(gp_id: int = 1, db: Session = Depends(get_db)):
    """Downloads Gram Sabha Decisions & Carryover tracker in PDF."""
    buf = generate_gram_sabha_decisions_pdf(db, gp_id=gp_id)
    filename = f"JalSetu_Gram_Sabha_Decisions_{gp_id}.pdf"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/task-closure/excel")
def download_task_closure_excel(gp_id: int = 1, db: Session = Depends(get_db)):
    """Downloads Task Closure & Field Verification Audit Trail in Excel."""
    buf = generate_task_closure_audit_excel(db, gp_id=gp_id)
    filename = f"JalSetu_Task_Closure_Audit_{gp_id}.xlsx"
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/task-closure/pdf")
def download_task_closure_pdf(gp_id: int = 1, db: Session = Depends(get_db)):
    """Downloads Task Closure & Field Verification Audit Trail in PDF."""
    buf = generate_task_closure_audit_pdf(db, gp_id=gp_id)
    filename = f"JalSetu_Task_Closure_Audit_{gp_id}.pdf"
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

@router.get("/panchayat", response_model=GramPanchayatResponse)
def get_panchayat_details(db: Session = Depends(get_db)):
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == 1).first()
    if not gp:
        gp = GramPanchayat(
            name="Karasangal Gram Panchayat",
            lgd_code="224150",
            block_name="Kundrathur",
            district_name="Kancheepuram",
            state_name="Tamil Nadu",
            pincode="601301",
            total_population=4200,
            total_households=950,
            total_wards=6,
            latitude=12.9157,
            longitude=80.0463
        )
        db.add(gp)
        db.commit()
        db.refresh(gp)
    return gp

@router.get("/water-budget")
def get_water_budget(financial_year: str = "2024-2025", db: Session = Depends(get_db)):
    """
    Computes village water budgeting demand and supply balance sheet.
    Aligns with PAI Theme 4 Indicator 9 (Water Budgeting Done & Approved).
    """
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == 1).first()
    pop = gp.total_population if gp else 4200
    
    # Domestic demand at Jal Jeevan Mission standard 55 LPCD (litres per capita per day)
    domestic_annual_ml = round((pop * 55 * 365) / 1_000_000, 2)
    livestock_annual_ml = round(domestic_annual_ml * 0.25, 2)
    agriculture_annual_ml = round(domestic_annual_ml * 1.8, 2)
    total_demand = round(domestic_annual_ml + livestock_annual_ml + agriculture_annual_ml, 2)

    # Supply calculation from registered water bodies & sources
    bodies = db.query(WaterBody).filter(WaterBody.gp_id == 1).all()
    surface_storage_ml = sum((b.storage_capacity_mcft or 1.0) * 28.317 for b in bodies) # 1 mcft ~ 28.317 ML
    surface_storage_ml = round(surface_storage_ml, 2) if surface_storage_ml > 0 else 65.4

    sources = db.query(WaterSource).filter(WaterSource.gp_id == 1).all()
    groundwater_yield_ml = round(len(sources) * 12.5, 2) if sources else 45.0
    rainwater_harvest_ml = 18.5 # RWH collected from public buildings & tanks

    total_supply = round(surface_storage_ml + groundwater_yield_ml + rainwater_harvest_ml, 2)
    net_surplus_deficit = round(total_supply - total_demand, 2)

    demand_list = [
        {"category": "Domestic Drinking & Sanitation (55 LPCD)", "quantity_million_litres": domestic_annual_ml, "demand_supply_type": "demand", "percentage": round((domestic_annual_ml/total_demand)*100, 1) if total_demand else 0, "remarks": f"Caters to {pop} residents at 55 LPCD norm"},
        {"category": "Livestock & Animal Husbandry", "quantity_million_litres": livestock_annual_ml, "demand_supply_type": "demand", "percentage": round((livestock_annual_ml/total_demand)*100, 1) if total_demand else 0, "remarks": "Cattle, goats and poultry drinking & washing"},
        {"category": "Agriculture & Irrigation (Micro-irrigation)", "quantity_million_litres": agriculture_annual_ml, "demand_supply_type": "demand", "percentage": round((agriculture_annual_ml/total_demand)*100, 1) if total_demand else 0, "remarks": "Critical seasonal irrigation for local crops"}
    ]

    supply_list = [
        {"category": "Surface Water (Karasangal Periya Eri & Ponds)", "quantity_million_litres": surface_storage_ml, "demand_supply_type": "supply", "percentage": round((surface_storage_ml/total_supply)*100, 1) if total_supply else 0, "remarks": f"Effective storage across {len(bodies)} community water bodies"},
        {"category": "Groundwater (Borewells & Open Wells)", "quantity_million_litres": groundwater_yield_ml, "demand_supply_type": "supply", "percentage": round((groundwater_yield_ml/total_supply)*100, 1) if total_supply else 0, "remarks": f"Yield from {len(sources)} public drinking water sources"},
        {"category": "Rainwater Harvesting Systems", "quantity_million_litres": rainwater_harvest_ml, "demand_supply_type": "supply", "percentage": round((rainwater_harvest_ml/total_supply)*100, 1) if total_supply else 0, "remarks": "Recharge structures on Panchayat buildings & schools"}
    ]

    return {
        "panchayat_name": gp.name if gp else "Karasangal Gram Panchayat",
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
def get_gram_sabha_resolution(gp_id: int = 1, db: Session = Depends(get_db)):
    """Generates official summary for Gram Sabha deliberation and PAI Theme 4 declaration."""
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    recalculate_gp_metrics(db, gp_id)
    
    data_points = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp_id).all()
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
        "panchayat_name": gp.name if gp else "Karasangal Gram Panchayat",
        "block": gp.block_name if gp else "Kundrathur",
        "district": gp.district_name if gp else "Kancheepuram",
        "state": gp.state_name if gp else "Tamil Nadu",
        "theme": "LSDG Theme 4: Water Sufficient Panchayat (जल पर्याप्त पंचायत / நீர் போதுமான கிராம பஞ்சாயத்து)",
        "composite_score": score["normalized_score"],
        "star_rating": score["star_rating"],
        "tier_label": score["tier_label"],
        "indicators": summary_items,
        "recommendation": "The Gram Sabha resolves to adopt this report and focus on desiltation of minor water bodies and 100% functional tap certification."
    }
