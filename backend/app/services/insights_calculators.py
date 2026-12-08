"""
Phase 9B Deterministic Calculation Modules for JalSetu.

KEY RULE: Every numeric calculation (gap tiers, RWH harvestable litres, cost/litre rankings,
water level trends, monthly water budget balances, scenario deficits, 90-day milestones,
and missing-data detection) is computed strictly by this tested Python code.
The AI provider is ONLY allowed to phrase/summarize pre-computed tool facts and never
performs arithmetic or invents missing values.
"""

import json
import os
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.models import (
    GramPanchayat, Indicator, IndicatorDataPoint, WaterSource, WaterBody,
    WaterLevelLog, RainfallConfig, PublicBuilding, WaterBudgetApproval, Evidence
)
from app.services.ai_tools import scrub_pii
from app.services.domain_actions import resolve_indicator

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))
PLAYBOOK_PATH = os.path.join(DATA_DIR, "indicator_playbooks.json")
RWH_CONFIG_PATH = os.path.join(DATA_DIR, "rwh_config.json")

MONTHS_INFO = [
    ("Jan", 31), ("Feb", 28), ("Mar", 31), ("Apr", 30),
    ("May", 31), ("Jun", 30), ("Jul", 31), ("Aug", 31),
    ("Sep", 30), ("Oct", 31), ("Nov", 30), ("Dec", 31),
]


def load_playbooks() -> Dict[str, Any]:
    with open(PLAYBOOK_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_rwh_config() -> Dict[str, Any]:
    with open(RWH_CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# 1. Configurable Gap Tier Classifier
# ---------------------------------------------------------------------------
def classify_gap_tier(
    achievement_pct: float,
    is_boolean: bool = False,
    boolean_value: Optional[bool] = None,
    priority_a_max: float = 60.0,
    priority_b_max: float = 85.0,
) -> str:
    """
    Classifies an indicator into A, B, or C using configurable boundaries:
    - Tier A: below priority_a_max (default < 60%) or uncertified boolean
    - Tier B: priority_a_max <= pct < priority_b_max (default 60% to < 85%)
    - Tier C: >= priority_b_max (default >= 85%) or certified boolean
    """
    if is_boolean:
        return "C" if bool(boolean_value) else "A"
    if achievement_pct < priority_a_max:
        return "A"
    if achievement_pct < priority_b_max:
        return "B"
    return "C"


# ---------------------------------------------------------------------------
# 2. Missing-Data Detector
# ---------------------------------------------------------------------------
def detect_missing_data(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    """
    Detects missing operational inputs (roof areas, water levels, rainfall, population)
    so the platform explicitly asks the user rather than guessing.
    """
    missing_items: List[Dict[str, Any]] = []

    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    if not gp or not gp.total_population or gp.total_population <= 0:
        missing_items.append({
            "field": "population",
            "entity": "GramPanchayat",
            "severity": "high",
            "prompt": "Gram Panchayat total population is missing or zero. Please enter the current GP population for accurate LPCD and water budget calculations."
        })

    rain_cfg = db.query(RainfallConfig).filter(RainfallConfig.gp_id == gp_id).first()
    if not rain_cfg or not rain_cfg.normal_annual_rainfall_mm or rain_cfg.normal_annual_rainfall_mm <= 0:
        missing_items.append({
            "field": "annual_rainfall_mm",
            "entity": "RainfallConfig",
            "severity": "high",
            "prompt": "Annual rainfall (mm) is not configured. Please provide local IMD/block rain-gauge annual rainfall."
        })

    buildings = db.query(PublicBuilding).filter(PublicBuilding.gp_id == gp_id).all()
    if not buildings:
        missing_items.append({
            "field": "public_buildings",
            "entity": "PublicBuilding",
            "severity": "medium",
            "prompt": "No public buildings are registered for RWH planning. Please add school/anganwadi/office roof measurements."
        })
    else:
        for b in buildings:
            if b.roof_area_sqm is None or b.roof_area_sqm <= 0:
                missing_items.append({
                    "field": "roof_area_sqm",
                    "entity": b.building_code,
                    "building_name": b.name,
                    "severity": "medium",
                    "prompt": f"Roof area (m2) is missing for {b.name} ({b.building_code}). Please measure and enter roof area instead of estimating."
                })
            if b.space_available_sqm is None:
                missing_items.append({
                    "field": "space_available_sqm",
                    "entity": b.building_code,
                    "building_name": b.name,
                    "severity": "low",
                    "prompt": f"Available yard space (m2) is missing for {b.name} ({b.building_code})."
                })

    # Check water level monitoring coverage
    sources = db.query(WaterSource).filter(WaterSource.gp_id == gp_id).all()
    bodies = db.query(WaterBody).filter(WaterBody.gp_id == gp_id).all()
    logged_codes = {
        row[0] for row in db.query(WaterLevelLog.asset_code).filter(WaterLevelLog.gp_id == gp_id).distinct().all()
    }
    unlogged_assets = [
        {"code": s.source_code, "name": s.name} for s in sources if s.source_code not in logged_codes
    ] + [
        {"code": b.body_code, "name": b.name} for b in bodies if b.body_code not in logged_codes
    ]
    if unlogged_assets:
        missing_items.append({
            "field": "water_levels",
            "entity": "WaterLevelLog",
            "count": len(unlogged_assets),
            "assets": unlogged_assets[:6],
            "severity": "medium",
            "prompt": f"{len(unlogged_assets)} water source(s)/body(s) have zero recorded water level readings. Log recent levels to improve trend & recharge prioritization."
        })

    return scrub_pii({
        "gp_id": gp_id,
        "has_missing_data": len(missing_items) > 0,
        "missing_count": len(missing_items),
        "missing_items": missing_items,
    })


# ---------------------------------------------------------------------------
# 3. Rainwater Harvesting (RWH) Calculator & Trend Analyzer
# ---------------------------------------------------------------------------
def calculate_rwh_harvestable_litres(
    roof_area_sqm: float,
    annual_rainfall_mm: float,
    runoff_coefficient: float = 0.8,
) -> float:
    """
    Harvestable litres/year = roof area (m2) * annual rainfall (mm) * runoff coefficient.
    (1 mm rainfall over 1 m2 = 1 litre before runoff loss.)
    """
    if roof_area_sqm <= 0 or annual_rainfall_mm <= 0 or runoff_coefficient <= 0:
        return 0.0
    return round(float(roof_area_sqm) * float(annual_rainfall_mm) * float(runoff_coefficient), 2)


def analyze_water_level_trends(
    db: Session,
    gp_id: int = 1,
    last_n: int = 5,
    low_pond_threshold_m: float = 3.0,
) -> Dict[str, Any]:
    """
    Analyzes water level trends over the last N readings per asset.
    - If well/borewell levels decline over recent readings -> raises recharge priority.
    - If pond/Eri levels are below threshold or falling -> recommends channel & pond desilting.
    """
    logs = (
        db.query(WaterLevelLog)
        .filter(WaterLevelLog.gp_id == gp_id)
        .order_by(WaterLevelLog.asset_code, WaterLevelLog.recorded_date.asc(), WaterLevelLog.id.asc())
        .all()
    )
    grouped: Dict[str, List[WaterLevelLog]] = {}
    for row in logs:
        grouped.setdefault(row.asset_code, []).append(row)

    falling_groundwater: List[Dict[str, Any]] = []
    low_ponds: List[Dict[str, Any]] = []
    asset_trends: List[Dict[str, Any]] = []

    for code, rows in grouped.items():
        recent = rows[-last_n:]
        latest = recent[-1]
        first = recent[0]
        delta = round(latest.level_value - first.level_value, 2) if len(recent) >= 2 else 0.0
        trend = "falling" if (len(recent) >= 2 and delta < 0) else ("rising" if delta > 0 else "stable")

        item = {
            "asset_code": code,
            "asset_name": latest.asset_name,
            "asset_type": latest.asset_type,
            "readings_analyzed": len(recent),
            "start_value": first.level_value,
            "latest_value": latest.level_value,
            "unit": latest.unit,
            "delta": delta,
            "trend": trend,
        }
        asset_trends.append(item)

        if latest.asset_type == "water_source" and trend == "falling":
            falling_groundwater.append(item)
        if latest.asset_type == "water_body":
            is_low = (latest.unit == "meters" and latest.level_value < low_pond_threshold_m) or (
                latest.unit == "percent" and latest.level_value < 45.0
            )
            if is_low or trend == "falling":
                low_ponds.append({**item, "low_level_flag": is_low})

    raise_recharge_priority = len(falling_groundwater) > 0
    suggest_desilting = len(low_ponds) > 0

    return {
        "raise_recharge_priority": raise_recharge_priority,
        "suggest_channel_and_pond_desilting": suggest_desilting,
        "falling_groundwater_sources": falling_groundwater,
        "low_surface_water_bodies": low_ponds,
        "asset_trends": asset_trends,
    }


def recommend_rwh_structure(
    annual_litres: float,
    space_available_sqm: Optional[float],
    soil_note: Optional[str],
    raise_recharge_priority: bool,
    rwh_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Selects optimal RWH structure & approximate cost range using deterministic rules."""
    structures = rwh_cfg["structures"]
    soil = (soil_note or "").lower()
    space = space_available_sqm if space_available_sqm is not None else 15.0

    # When groundwater levels are falling, favor percolation/recharge structures over closed storage tanks
    if raise_recharge_priority or "clay" in soil:
        if "clay" in soil and ("sand" in soil or "aquifer" in soil or annual_litres >= 100_000):
            key = "percolation_pit_with_bore"
            reason = "Percolation pit with bore shaft prioritizes deep aquifer recharge and bypasses clay topsoil."
        elif space >= 30.0 and annual_litres >= 200_000:
            key = "recharge_trench"
            reason = "Large roof runoff and ample space support linear recharge trench."
        else:
            key = "recharge_pit"
            reason = "Filter media recharge pit boosts local groundwater levels effectively."
    elif space < 10.0 or "rock" in soil or "impermeable" in soil:
        key = "storage_tank"
        reason = "Limited open yard or low-permeability ground favors direct rooftop storage tank."
    elif space >= 30.0 and annual_litres >= 200_000:
        key = "recharge_trench"
        reason = "High roof volume + >30 sqm open space suits a linear recharge trench."
    else:
        key = "recharge_pit"
        reason = "Standard filter media recharge pit matches space and soil permeability."

    spec = structures[key]
    mid_cost = float(spec["approx_mid_cost_inr"])
    litres_per_rupee = round(annual_litres / mid_cost, 2) if mid_cost > 0 else 0.0

    return {
        "recommended_structure_type": key,
        "recommended_structure_label": spec["label"],
        "recommendation_reason": reason,
        "approx_cost_min_inr": spec["approx_cost_min_inr"],
        "approx_cost_max_inr": spec["approx_cost_max_inr"],
        "approx_mid_cost_inr": spec["approx_mid_cost_inr"],
        "cost_label": f"INR {spec['approx_cost_min_inr']:,} - {spec['approx_cost_max_inr']:,} (approximate)",
        "litres_per_rupee": litres_per_rupee,
    }


def build_rwh_plan(
    db: Session,
    gp_id: int = 1,
    annual_rainfall_override_mm: Optional[float] = None,
) -> Dict[str, Any]:
    """Generates full ranked Rainwater Harvesting planner with IND_03 impact & level trends."""
    rwh_cfg = load_rwh_config()
    rain_cfg = db.query(RainfallConfig).filter(RainfallConfig.gp_id == gp_id).first()
    annual_rain_mm = (
        float(annual_rainfall_override_mm)
        if annual_rainfall_override_mm is not None
        else (float(rain_cfg.normal_annual_rainfall_mm) if rain_cfg and rain_cfg.normal_annual_rainfall_mm else None)
    )

    trends = analyze_water_level_trends(db, gp_id=gp_id)
    missing = detect_missing_data(db, gp_id=gp_id)
    buildings = db.query(PublicBuilding).filter(PublicBuilding.gp_id == gp_id).all()

    total_buildings = len(buildings)
    currently_active = sum(1 for b in buildings if b.has_existing_rwh)

    if annual_rain_mm is None or annual_rain_mm <= 0:
        return scrub_pii({
            "label": "AI suggestion, verify",
            "status": "missing_data",
            "message": "Annual rainfall (mm) is missing. Please configure rainfall before computing harvestable litres.",
            "missing_data": missing,
            "data_used": ["RainfallConfig", "PublicBuilding", "WaterLevelLog"],
        })

    coeffs = rwh_cfg["runoff_coefficients"]
    evaluated_buildings: List[Dict[str, Any]] = []
    missing_roofs: List[str] = []

    for b in buildings:
        if b.roof_area_sqm is None or b.roof_area_sqm <= 0:
            missing_roofs.append(f"{b.name} ({b.building_code})")
            continue

        coeff = float(coeffs.get(b.roof_type or "default", coeffs["default"]))
        annual_litres = calculate_rwh_harvestable_litres(b.roof_area_sqm, annual_rain_mm, coeff)
        rec = recommend_rwh_structure(
            annual_litres=annual_litres,
            space_available_sqm=b.space_available_sqm,
            soil_note=b.soil_note,
            raise_recharge_priority=trends["raise_recharge_priority"],
            rwh_cfg=rwh_cfg,
        )
        # Priority boost if structure is missing RWH or groundwater is falling near its asset
        needs_install = not b.has_existing_rwh
        score_rank = rec["litres_per_rupee"] * (1.25 if needs_install else 0.5)
        if trends["raise_recharge_priority"] and rec["recommended_structure_type"] != "storage_tank":
            score_rank *= 1.15

        evaluated_buildings.append({
            "building_code": b.building_code,
            "name": b.name,
            "building_type": b.building_type,
            "ward_no": b.ward_no,
            "roof_area_sqm": b.roof_area_sqm,
            "roof_type": b.roof_type,
            "runoff_coefficient": coeff,
            "has_existing_rwh": b.has_existing_rwh,
            "space_available_sqm": b.space_available_sqm,
            "soil_note": b.soil_note,
            "harvestable_litres_per_year": annual_litres,
            **rec,
            "priority_rank_score": round(score_rank, 2),
        })

    # Rank needing RWH first, then highest harvestable litres per rupee
    evaluated_buildings.sort(key=lambda x: (not x["has_existing_rwh"], x["litres_per_rupee"]), reverse=True)
    candidates_needing_rwh = [b for b in evaluated_buildings if not b["has_existing_rwh"]]

    # Projected IND_03 impact if top uncovered buildings (up to 3) are completed
    top_n = candidates_needing_rwh[:3]
    projected_active = currently_active + len(top_n)
    current_ind03_pct = round((currently_active / total_buildings) * 100.0, 2) if total_buildings else 0.0
    projected_ind03_pct = round((projected_active / total_buildings) * 100.0, 2) if total_buildings else 0.0

    advisory_notes: List[str] = []
    if trends["raise_recharge_priority"]:
        advisory_notes.append(
            "AI suggestion, verify: Water level logs show declining borewell/well readings; recharge structures are prioritized over closed tanks."
        )
    if trends["suggest_channel_and_pond_desilting"]:
        advisory_notes.append(
            "AI suggestion, verify: Pond/Eri water levels are low or declining; prioritize feeder channel clearing and pond desilting."
        )
    if missing_roofs:
        advisory_notes.append(
            f"Missing roof area measurements for {len(missing_roofs)} building(s): {', '.join(missing_roofs)}."
        )

    return scrub_pii({
        "label": "AI suggestion, verify",
        "annual_rainfall_mm": annual_rain_mm,
        "rainfall_source_note": rwh_cfg["rainfall_source_note"],
        "cost_disclaimer": rwh_cfg["cost_disclaimer"],
        "water_level_trends": trends,
        "total_public_buildings": total_buildings,
        "buildings_with_existing_rwh": currently_active,
        "buildings_needing_rwh": len(candidates_needing_rwh),
        "ranked_buildings": evaluated_buildings,
        "projected_ind_03_impact": {
            "current_ratio": f"{currently_active}/{total_buildings}",
            "current_percentage": current_ind03_pct,
            "top_buildings_to_complete": [b["building_code"] for b in top_n],
            "projected_ratio": f"{projected_active}/{total_buildings}",
            "projected_percentage": projected_ind03_pct,
            "percentage_gain": round(projected_ind03_pct - current_ind03_pct, 2),
        },
        "advisory_notes": advisory_notes,
        "missing_roof_buildings": missing_roofs,
        "data_used": [
            f"RainfallConfig ({annual_rain_mm} mm)",
            f"PublicBuilding ({total_buildings} buildings)",
            f"WaterLevelLog ({len(trends['asset_trends'])} monitored assets)",
        ],
    })


# ---------------------------------------------------------------------------
# 4. Water Budget Generator (Indicator 9) with 3 Scenarios
# ---------------------------------------------------------------------------
def generate_monthly_water_budget(
    population: int,
    lpcd: float = 55.0,
    annual_rainfall_mm: float = 1210.0,
    monthly_rainfall_weights: Optional[Dict[str, float]] = None,
    annual_source_yield_ml: float = 110.0,
    annual_rwh_and_recharge_ml: float = 84.0,
    livestock_annual_ml: Optional[float] = None,
    institutional_annual_ml: Optional[float] = None,
    irrigation_annual_ml: Optional[float] = 0.0,
    initial_surface_storage_ml: float = 25.0,
    dry_year_rainfall_reduction_pct: float = 30.0,
    crisis_supply_disruption_pct: float = 40.0,
) -> Dict[str, Any]:
    """
    Pure, deterministic month-by-month water budget computation across Normal, Dry Year, and Crisis scenarios.
    """
    rwh_cfg = load_rwh_config()
    weights = monthly_rainfall_weights or rwh_cfg["budget_defaults"]["monthly_rainfall_weights"]

    assumptions: List[str] = []
    if livestock_annual_ml is None:
        livestock_annual_ml = round(((population * lpcd * 365.0) / 1_000_000.0) * 0.20, 2)
        assumptions.append(f"Livestock demand assumed at 20% of domestic demand ({livestock_annual_ml} ML/yr) — verify census.")
    if institutional_annual_ml is None:
        institutional_annual_ml = round(((population * lpcd * 365.0) / 1_000_000.0) * 0.08, 2)
        assumptions.append(f"Institutional demand (schools/AWCs/GP) assumed at 8% of domestic demand ({institutional_annual_ml} ML/yr).")

    irrig_yr = float(irrigation_annual_ml or 0.0)

    def _run_scenario(name: str, rain_factor: float, yield_factor: float, note: str) -> Dict[str, Any]:
        monthly_rows: List[Dict[str, Any]] = []
        storage = float(initial_surface_storage_ml)
        total_dem = 0.0
        total_sup = 0.0
        deficit_months: List[str] = []
        storage_exhausted_months: List[str] = []

        # Base groundwater/source yield per month (slightly lower in summer months Mar-May)
        summer_months = {"Mar", "Apr", "May", "Jun"}

        for month_name, days in MONTHS_INFO:
            dom_ml = (population * lpcd * days) / 1_000_000.0
            live_ml = livestock_annual_ml * (days / 365.0)
            inst_ml = institutional_annual_ml * (days / 365.0)
            # Irrigation concentrated in Jul-Feb cropping months; lighter in summer
            irr_weight = 0.04 if month_name in summer_months else (0.84 / 8.0)
            irr_ml = irrig_yr * irr_weight
            month_demand = round(dom_ml + live_ml + inst_ml + irr_ml, 2)

            season_yield_factor = 0.80 if month_name in summer_months else 1.10
            source_ml = (annual_source_yield_ml / 12.0) * season_yield_factor * yield_factor
            w = float(weights.get(month_name, 1.0 / 12.0))
            rain_recharge_ml = annual_rwh_and_recharge_ml * w * rain_factor
            month_supply = round(source_ml + rain_recharge_ml, 2)

            net = round(month_supply - month_demand, 2)
            storage = round(max(0.0, storage + net), 2)
            is_deficit = net < 0
            if is_deficit:
                deficit_months.append(month_name)
                if storage <= 0.0:
                    storage_exhausted_months.append(month_name)

            total_dem += month_demand
            total_sup += month_supply
            monthly_rows.append({
                "month": month_name,
                "days": days,
                "demand_ml": month_demand,
                "domestic_ml": round(dom_ml, 2),
                "other_demand_ml": round(live_ml + inst_ml + irr_ml, 2),
                "supply_ml": month_supply,
                "source_yield_ml": round(source_ml, 2),
                "rain_recharge_ml": round(rain_recharge_ml, 2),
                "net_balance_ml": net,
                "ending_storage_ml": storage,
                "is_deficit_month": is_deficit,
            })

        avg_daily_demand_ml = total_dem / 365.0 if total_dem > 0 else 0.001
        days_of_storage = round(initial_surface_storage_ml / avg_daily_demand_ml, 1)

        return {
            "scenario": name,
            "description": note,
            "total_annual_demand_ml": round(total_dem, 2),
            "total_annual_supply_ml": round(total_sup, 2),
            "net_annual_balance_ml": round(total_sup - total_dem, 2),
            "deficit_months": deficit_months,
            "deficit_month_count": len(deficit_months),
            "storage_exhausted_months": storage_exhausted_months,
            "days_of_storage_buffer": days_of_storage,
            "monthly_breakdown": monthly_rows,
        }

    dry_factor = max(0.0, 1.0 - (dry_year_rainfall_reduction_pct / 100.0))
    crisis_yield_factor = max(0.0, 1.0 - (crisis_supply_disruption_pct / 100.0))

    scenarios = {
        "normal": _run_scenario(
            "normal",
            rain_factor=1.0,
            yield_factor=1.0,
            note="Normal rainfall and baseline drinking water source yields.",
        ),
        "dry_year": _run_scenario(
            "dry_year",
            rain_factor=dry_factor,
            yield_factor=0.85,
            note=f"Dry year scenario: rainfall reduced by {dry_year_rainfall_reduction_pct}% and 15% lower groundwater yield.",
        ),
        "crisis": _run_scenario(
            "crisis",
            rain_factor=0.60,
            yield_factor=crisis_yield_factor,
            note=f"Crisis scenario: {crisis_supply_disruption_pct}% supply disruption (pump failure/contamination) + low rainfall.",
        ),
    }

    return {
        "assumptions": assumptions,
        "scenarios": scenarios,
        "parameters": {
            "population": population,
            "lpcd_norm": lpcd,
            "annual_rainfall_mm": annual_rainfall_mm,
            "dry_year_rainfall_reduction_pct": dry_year_rainfall_reduction_pct,
            "crisis_supply_disruption_pct": crisis_supply_disruption_pct,
            "livestock_annual_ml": livestock_annual_ml,
            "institutional_annual_ml": institutional_annual_ml,
            "irrigation_annual_ml": irrig_yr,
        },
    }


def build_water_budget_report(
    db: Session,
    gp_id: int = 1,
    financial_year: str = "2024-2025",
    override_params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Builds the full DB-backed Indicator 9 3-scenario Water Budget & VDP security draft."""
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    rain_cfg = db.query(RainfallConfig).filter(RainfallConfig.gp_id == gp_id).first()
    sources = db.query(WaterSource).filter(WaterSource.gp_id == gp_id).all()
    bodies = db.query(WaterBody).filter(WaterBody.gp_id == gp_id).all()
    approval = (
        db.query(WaterBudgetApproval)
        .filter(WaterBudgetApproval.gp_id == gp_id, WaterBudgetApproval.financial_year == financial_year)
        .order_by(WaterBudgetApproval.id.desc())
        .first()
    )

    p = override_params or {}
    pop = int(p.get("population") or (approval.population if approval else None) or (gp.total_population if gp else 4200))
    lpcd = float(p.get("lpcd_norm") or (approval.lpcd_norm if approval else 55.0))
    dry_pct = float(p.get("dry_year_rainfall_reduction_pct") or (approval.dry_year_rainfall_reduction_pct if approval else 30.0))
    crisis_pct = float(p.get("crisis_supply_disruption_pct") or (approval.crisis_supply_disruption_pct if approval else 40.0))
    include_irrig = bool(p.get("include_irrigation", approval.include_irrigation if approval else True))

    annual_rain_mm = float(p.get("annual_rainfall_mm") or (rain_cfg.normal_annual_rainfall_mm if rain_cfg else 1210.0))
    source_yield_ml = float(p.get("annual_source_yield_ml") or (len(sources) * 12.5 if sources else 62.5))
    surface_cap_ml = sum((b.storage_capacity_mcft or 0.5) * 28.317 for b in bodies) if bodies else 65.4
    rwh_est_ml = round(
        (rain_cfg.rooftop_catchment_sqm * (annual_rain_mm / 1000.0) * rain_cfg.runoff_coefficient * 1000.0) / 1_000_000.0,
        2
    ) if rain_cfg else 18.5
    recharge_and_rwh_ml = round(surface_cap_ml + rwh_est_ml, 2)

    irrig_ml = float(p.get("irrigation_ml")) if p.get("irrigation_ml") is not None else (
        float(approval.irrigation_ml) if (include_irrig and approval and approval.irrigation_ml is not None)
        else (151.76 if include_irrig else 0.0)
    )
    livestock_ml = float(p["livestock_ml"]) if p.get("livestock_ml") is not None else (
        float(approval.livestock_ml) if approval and approval.livestock_ml is not None else None
    )
    institutional_ml = float(p["institutional_ml"]) if p.get("institutional_ml") is not None else (
        float(approval.institutional_ml) if approval and approval.institutional_ml is not None else None
    )

    calc = generate_monthly_water_budget(
        population=pop,
        lpcd=lpcd,
        annual_rainfall_mm=annual_rain_mm,
        annual_source_yield_ml=source_yield_ml,
        annual_rwh_and_recharge_ml=recharge_and_rwh_ml,
        livestock_annual_ml=livestock_ml,
        institutional_annual_ml=institutional_ml,
        irrigation_annual_ml=irrig_ml,
        initial_surface_storage_ml=round(surface_cap_ml * 0.35, 2),
        dry_year_rainfall_reduction_pct=dry_pct,
        crisis_supply_disruption_pct=crisis_pct,
    )

    has_evidence = bool(approval and approval.evidence_id is not None)
    is_approved = bool(approval and approval.is_approved_by_officer)
    ind09_green_eligible = is_approved and has_evidence

    dry_deficits = calc["scenarios"]["dry_year"]["deficit_months"]
    crisis_deficits = calc["scenarios"]["crisis"]["deficit_months"]

    draft_vdp_plan = {
        "title": f"Village Development Plan — Water Security Chapter ({gp.name if gp else f'GP #{gp_id}'}, FY {financial_year})",
        "label": "AI suggestion, verify",
        "sections": [
            {
                "heading": "1. Drinking Water Priority Allocation (55 LPCD Guarantee)",
                "text": (
                    f"For {pop} residents at {lpcd} LPCD, minimum drinking water demand is "
                    f"{round((pop * lpcd * 365) / 1_000_000, 2)} ML/year, protected ahead of irrigation extraction."
                ),
            },
            {
                "heading": "2. Drought & Crisis Contingency Measures",
                "text": (
                    f"Dry-year deficit months detected: {', '.join(dry_deficits) if dry_deficits else 'None'}. "
                    f"Crisis scenario deficit months: {', '.join(crisis_deficits) if crisis_deficits else 'None'}. "
                    "AI suggestion, verify: Pre-position tanker roster, repair standby borewells, and desilt feeder channels before October NE monsoon."
                ),
            },
            {
                "heading": "3. Governance Gate for Indicator 9",
                "text": (
                    "Indicator 9 turns Green ONLY after a Panchayat Officer formally approves this Water Budget AND links uploaded Gram Sabha documentary evidence."
                ),
            },
        ],
    }

    return scrub_pii({
        "panchayat_name": gp.name if gp else f"Gram Panchayat #{gp_id}",
        "financial_year": financial_year,
        "label": "AI suggestion, verify",
        **calc,
        "governance_status": {
            "is_approved_by_officer": is_approved,
            "has_verified_evidence": has_evidence,
            "evidence_id": approval.evidence_id if approval else None,
            "ind_09_can_be_green": ind09_green_eligible,
            "rule_note": "Indicator 9 turns green only after an officer approves the budget and uploads evidence.",
        },
        "draft_vdp_water_security_plan": draft_vdp_plan,
        "data_used": [
            f"GramPanchayat (population={pop})",
            f"WaterSource ({len(sources)} sources, yield={source_yield_ml} ML)",
            f"WaterBody ({len(bodies)} bodies, storage={round(surface_cap_ml, 2)} ML)",
            f"RainfallConfig ({annual_rain_mm} mm)",
        ],
    })


# ---------------------------------------------------------------------------
# 5. Indicator Advisor (Playbook + Live Data + Optional AI Wording)
# ---------------------------------------------------------------------------
def build_indicator_advice(
    db: Session,
    indicator_ref: Any,
    gp_id: int = 1,
    priority_a_max: float = 60.0,
    priority_b_max: float = 85.0,
) -> Dict[str, Any]:
    """Builds structured indicator advice strictly grounded in JSON playbook + live DB numbers."""
    ind = resolve_indicator(db, indicator_ref)
    if not ind:
        raise ValueError(f"Indicator '{indicator_ref}' not found.")

    dp = db.query(IndicatorDataPoint).filter(
        IndicatorDataPoint.indicator_id == ind.id,
        IndicatorDataPoint.gp_id == gp_id
    ).first()

    raw_val = dp.calculated_percentage if dp else 0.0
    is_bool = ind.indicator_type == "boolean"
    ach_pct = (100.0 if (is_bool and dp and dp.boolean_value) else 0.0) if is_bool else (
        round(min(100.0, (raw_val / ind.target_value) * 100.0), 2) if ind.target_value > 0 else raw_val
    )

    tier = classify_gap_tier(
        ach_pct,
        is_boolean=is_bool,
        boolean_value=(dp.boolean_value if dp else False),
        priority_a_max=priority_a_max,
        priority_b_max=priority_b_max,
    )

    playbooks_doc = load_playbooks()
    pb = playbooks_doc["playbooks"].get(ind.code, {})
    trends = analyze_water_level_trends(db, gp_id=gp_id)
    missing = detect_missing_data(db, gp_id=gp_id)

    data_used = [
        f"{ind.code} current={raw_val}{ind.unit} (achievement={ach_pct}%, tier={tier})",
        f"Target={ind.target_value}{ind.unit}, Weight={ind.current_weight}",
    ]
    if dp and dp.numerator_value is not None and dp.denominator_value is not None:
        data_used.append(f"Ratio={dp.numerator_value}/{dp.denominator_value}")
    if ind.code == "IND_03" and trends["raise_recharge_priority"]:
        data_used.append("WaterLevelLog: falling groundwater trend detected")
    if ind.code == "IND_04" and trends["suggest_channel_and_pond_desilting"]:
        data_used.append("WaterLevelLog: low pond/Eri water levels")

    actions = []
    for act in pb.get("recommended_actions", []):
        actions.append({
            "title": act["title"],
            "owner_role": act.get("owner_role", pb.get("responsible_role", "field_worker")),
            "due_in_days": int(act.get("due_in_days", 14)),
            "resources": act.get("resources", ""),
            "data_used": data_used,
        })

    risks = list(pb.get("risks", []))
    if missing["has_missing_data"]:
        risks.append(f"Missing baseline inputs ({missing['missing_count']} item(s)) may lower planning precision.")

    confidence = "high" if (dp is not None and not missing["has_missing_data"]) else (
        "medium" if dp is not None else "low"
    )

    summary = (
        f"AI suggestion, verify: {ind.code} ({ind.name_en}) is in Priority Tier {tier} "
        f"with {ach_pct}% achievement against target {ind.target_value}{ind.unit}. "
        f"Typical remediation window: {pb.get('typical_timeline_days', 30)} days under {pb.get('responsible_role', 'panchayat_officer')}."
    )

    return scrub_pii({
        "gp_id": gp_id,
        "label": "AI suggestion, verify",
        "indicator_code": ind.code,
        "indicator_name": ind.name_en,
        "gap_tier": tier,
        "achievement_percentage": ach_pct,
        "summary": summary,
        "causes": pb.get("common_causes", []),
        "actions": actions,
        "funding_routes": pb.get("funding_routes", []),
        "risks": risks,
        "confidence": confidence,
        "data_used": data_used,
        "typical_timeline_days": pb.get("typical_timeline_days", 30),
    })


# ---------------------------------------------------------------------------
# 6. 90-Day Implementation Plan Generator
# ---------------------------------------------------------------------------
def build_90_day_implementation_plan(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    """Combines top A/B/C gaps, RWH priority, and Water Budget milestones into a 90-day roadmap."""
    playbooks_doc = load_playbooks()
    thresholds = playbooks_doc["thresholds"]
    p_a_max = thresholds.get("priority_a_max_pct", 60.0)
    p_b_max = thresholds.get("priority_b_max_pct", 85.0)

    indicators = db.query(Indicator).order_by(Indicator.number).all()
    advices: List[Dict[str, Any]] = []
    for ind in indicators:
        adv = build_indicator_advice(db, ind.code, gp_id=gp_id, priority_a_max=p_a_max, priority_b_max=p_b_max)
        advices.append(adv)

    # Sort Tier A first, then Tier B, then lowest achievement
    tier_order = {"A": 0, "B": 1, "C": 2}
    advices.sort(key=lambda a: (tier_order.get(a["gap_tier"], 2), a["achievement_percentage"]))

    rwh_plan = build_rwh_plan(db, gp_id=gp_id)
    missing = detect_missing_data(db, gp_id=gp_id)

    milestones: List[Dict[str, Any]] = []
    week_cursor = 1

    # Prioritize Priority A & B indicators first; include top C maintenance check if all green
    focus_advices = [a for a in advices if a["gap_tier"] in ("A", "B")]
    if not focus_advices:
        focus_advices = advices[:4]

    prev_milestone_id = None
    for idx, adv in enumerate(focus_advices, start=1):
        for a_idx, act in enumerate(adv["actions"], start=1):
            start_week = min(12, max(1, week_cursor))
            end_week = min(13, max(start_week + 1, min(13, (act["due_in_days"] // 7) + start_week)))
            ms_id = f"MS-{adv['indicator_code']}-{a_idx}"
            dep = prev_milestone_id if a_idx > 1 else "Baseline data & missing inputs verified"
            milestones.append({
                "milestone_id": ms_id,
                "week_window": f"Week {start_week} - Week {end_week}",
                "day_window": f"Days {(start_week - 1) * 7 + 1}-{min(90, end_week * 7)}",
                "indicator_code": adv["indicator_code"],
                "gap_tier": adv["gap_tier"],
                "title": act["title"],
                "owner_role": act["owner_role"],
                "due_in_days": act["due_in_days"],
                "due_date": (date.today() + timedelta(days=min(90, act["due_in_days"]))).isoformat(),
                "resources": act["resources"],
                "dependencies": dep,
                "funding_route": adv["funding_routes"][0] if adv["funding_routes"] else "GP O&M (verify eligibility with the Block office)",
                "data_used": act["data_used"],
            })
            prev_milestone_id = ms_id
        week_cursor = min(11, week_cursor + 2)

    return scrub_pii({
        "label": "AI suggestion, verify",
        "plan_horizon_days": 90,
        "generated_date": date.today().isoformat(),
        "focus_gaps_count": len(focus_advices),
        "top_gaps": [
            {
                "indicator_code": a["indicator_code"],
                "indicator_name": a["indicator_name"],
                "gap_tier": a["gap_tier"],
                "achievement_percentage": a["achievement_percentage"],
            }
            for a in focus_advices
        ],
        "rwh_top_candidate": rwh_plan.get("ranked_buildings", [None])[0],
        "milestones": milestones,
        "missing_data": missing,
        "data_used": [
            f"{len(indicators)} PAI Theme 4 indicators",
            f"RWH Planner ({rwh_plan.get('total_public_buildings', 0)} buildings)",
            "WaterLevelLog trends",
        ],
    })
