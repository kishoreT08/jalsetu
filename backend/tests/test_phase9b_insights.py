from datetime import date, timedelta
from app.core.database import SessionLocal
from app.models.models import (
    PublicBuilding, RainfallConfig, WaterLevelLog, Task, Evidence,
    Indicator, IndicatorDataPoint, User
)
from app.services.insights_calculators import (
    classify_gap_tier, calculate_rwh_harvestable_litres,
    generate_monthly_water_budget, detect_missing_data,
    analyze_water_level_trends, build_rwh_plan
)


def test_gap_tier_boundaries_at_60_and_85():
    """Acceptance Check: Exact gap tier boundaries at 60% and 85%, plus booleans & custom thresholds."""
    assert classify_gap_tier(0.0) == "A"
    assert classify_gap_tier(59.99) == "A"
    assert classify_gap_tier(60.0) == "B"
    assert classify_gap_tier(84.99) == "B"
    assert classify_gap_tier(85.0) == "C"
    assert classify_gap_tier(100.0) == "C"
    assert classify_gap_tier(100.0, is_boolean=True, boolean_value=False) == "A"
    assert classify_gap_tier(0.0, is_boolean=True, boolean_value=True) == "C"
    # Configurable thresholds check
    assert classify_gap_tier(65.0, priority_a_max=70.0, priority_b_max=90.0) == "A"


def test_rwh_hand_calculated_harvestable_litres():
    """Acceptance Check: 100 m2 x 900 mm x 0.8 = 72,000 litres per year."""
    assert calculate_rwh_harvestable_litres(100.0, 900.0, 0.8) == 72000.0
    assert calculate_rwh_harvestable_litres(250.0, 1000.0, 0.9) == 225000.0
    assert calculate_rwh_harvestable_litres(0.0, 900.0, 0.8) == 0.0


def test_water_budget_with_known_deficit_month_and_scenarios():
    """Acceptance Check: Budget with hand-verifiable deficit months and 3 scenarios."""
    # Hand-constructed deficit scenario:
    # Population 10,000 at 55 LPCD = 0.55 ML/day (~16.5-17.05 ML/month domestic alone)
    # Annual source yield only 60 ML (~4-5.5 ML/month) and rain/recharge 20 ML -> severe deficit every dry month
    res = generate_monthly_water_budget(
        population=10000,
        lpcd=55.0,
        annual_rainfall_mm=800.0,
        annual_source_yield_ml=60.0,
        annual_rwh_and_recharge_ml=20.0,
        livestock_annual_ml=0.0,
        institutional_annual_ml=0.0,
        irrigation_annual_ml=0.0,
        initial_surface_storage_ml=10.0,
        dry_year_rainfall_reduction_pct=30.0,
        crisis_supply_disruption_pct=40.0,
    )
    normal = res["scenarios"]["normal"]
    dry = res["scenarios"]["dry_year"]
    crisis = res["scenarios"]["crisis"]

    # Apr domestic demand = 10000 * 55 * 30 / 1e6 = 16.5 ML
    apr = next(m for m in normal["monthly_breakdown"] if m["month"] == "Apr")
    assert apr["demand_ml"] == 16.5
    assert "Apr" in normal["deficit_months"]
    assert dry["total_annual_supply_ml"] < normal["total_annual_supply_ml"]
    assert crisis["total_annual_supply_ml"] < dry["total_annual_supply_ml"]


def test_missing_data_detector_asks_instead_of_guessing(client):
    """Acceptance Check: Missing inputs are explicitly detected and asked for instead of inventing numbers."""
    db = SessionLocal()
    try:
        b = db.query(PublicBuilding).first()
        b.roof_area_sqm = None
        rain = db.query(RainfallConfig).first()
        rain.normal_annual_rainfall_mm = 0.0
        db.commit()

        missing = detect_missing_data(db, gp_id=1)
        assert missing["has_missing_data"] is True
        fields = {m["field"] for m in missing["missing_items"]}
        assert "roof_area_sqm" in fields
        assert "annual_rainfall_mm" in fields

        # Verify RWH planner refuses to guess rainfall when missing
        rwh_resp = client.get("/api/insights/rwh-planner")
        assert rwh_resp.status_code == 200
        assert rwh_resp.json()["status"] == "missing_data"
    finally:
        db.close()


def test_falling_water_levels_raise_recharge_priority():
    """Acceptance Check: Falling borewell/well levels raise recharge priority; low pond triggers desilting suggestion."""
    db = SessionLocal()
    try:
        worker = db.query(User).filter(User.username == "worker_karasangal").first()
        today = date.today()
        # Simulate steadily falling water table in borewell SRC-BW-01
        db.add_all([
            WaterLevelLog(
                gp_id=1, asset_type="water_source", asset_id=2,
                asset_code="SRC-BW-01", asset_name="Borewell 1",
                level_value=14.0, unit="meters", recorded_date=today - timedelta(days=15),
                recorded_by_id=worker.id,
            ),
            WaterLevelLog(
                gp_id=1, asset_type="water_source", asset_id=2,
                asset_code="SRC-BW-01", asset_name="Borewell 1",
                level_value=9.5, unit="meters", recorded_date=today - timedelta(days=2),
                recorded_by_id=worker.id,
            ),
            # Low pond level in Chithanoor Kulam
            WaterLevelLog(
                gp_id=1, asset_type="water_body", asset_id=2,
                asset_code="WB-KAR-KULAM-01", asset_name="Chithanoor Kulam",
                level_value=1.6, unit="meters", recorded_date=today,
                recorded_by_id=worker.id,
            ),
        ])
        db.commit()

        trends = analyze_water_level_trends(db, gp_id=1)
        assert trends["raise_recharge_priority"] is True
        assert trends["suggest_channel_and_pond_desilting"] is True

        plan = build_rwh_plan(db, gp_id=1)
        assert plan["label"] == "AI suggestion, verify"
        # Top building without RWH should recommend a recharge structure, not closed storage_tank
        needing = [b for b in plan["ranked_buildings"] if not b["has_existing_rwh"]]
        assert len(needing) >= 1
        assert needing[0]["recommended_structure_type"] != "storage_tank"
        assert "projected_ind_03_impact" in plan
    finally:
        db.close()


def test_indicator_advisor_data_used_and_create_tasks_with_confirmation(client, officer_token):
    """Verify Advisor output schema, data_used list, AI suggestion label, and confirmable task proposals."""
    adv_resp = client.get("/api/insights/indicator-advisor/IND_03")
    assert adv_resp.status_code == 200
    adv = adv_resp.json()
    assert adv["label"] == "AI suggestion, verify"
    assert len(adv["data_used"]) >= 1
    assert len(adv["causes"]) >= 1
    assert len(adv["actions"]) >= 1
    assert any("verify eligibility with the Block office" in f for f in adv["funding_routes"])
    assert "data_used" in adv["actions"][0]

    # Propose tasks from plan -> must NOT save directly into tasks table until confirmed
    db = SessionLocal()
    initial_tasks = db.query(Task).count()
    db.close()

    prop_resp = client.post(
        "/api/insights/indicator-advisor/IND_03/propose-tasks",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert prop_resp.status_code == 200
    pdata = prop_resp.json()
    assert pdata["requires_confirmation"] is True
    assert pdata["proposed_tasks_count"] >= 1

    db = SessionLocal()
    assert db.query(Task).count() == initial_tasks  # still unconfirmed!
    db.close()

    # Confirm the first proposed task
    first_action_id = pdata["proposed_actions"][0]["action_id"]
    conf_resp = client.post(
        f"/api/ai/actions/{first_action_id}/confirm",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert conf_resp.status_code == 200

    db = SessionLocal()
    assert db.query(Task).count() == initial_tasks + 1
    db.close()


def test_water_budget_approval_requires_evidence_and_exports(client, officer_token):
    """Verify Indicator 9 approval gate requires evidence and exports generate valid PDF & Excel."""
    # Reject without evidence_id
    bad = client.post(
        "/api/insights/water-budget-generator/approve",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"financial_year": "2024-2025", "evidence_id": None},
    )
    assert bad.status_code == 400
    assert "evidence" in bad.json()["detail"].lower()

    # Approve with real evidence
    db = SessionLocal()
    ev = db.query(Evidence).first()
    db.close()
    ok = client.post(
        "/api/insights/water-budget-generator/approve",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"financial_year": "2024-2025", "evidence_id": ev.id},
    )
    assert ok.status_code == 200
    assert ok.json()["ind_09_achieved"] is True

    # Verify PDF and Excel exports
    pdf_r = client.get("/api/insights/water-budget-generator/pdf")
    assert pdf_r.status_code == 200
    assert pdf_r.content.startswith(b"%PDF")

    xlsx_r = client.get("/api/insights/water-budget-generator/excel")
    assert xlsx_r.status_code == 200
    assert xlsx_r.content[:2] == b"PK"

    # Verify 90-day implementation plan & PDF export
    p90 = client.get("/api/insights/implementation-plan")
    assert p90.status_code == 200
    assert p90.json()["label"] == "AI suggestion, verify"
    assert len(p90.json()["milestones"]) >= 1

    p90_pdf = client.get("/api/insights/implementation-plan/pdf")
    assert p90_pdf.status_code == 200
    assert p90_pdf.content.startswith(b"%PDF")
