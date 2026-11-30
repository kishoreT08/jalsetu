def test_water_assets_list(client):
    res = client.get("/api/v1/assets")
    assert res.status_code == 200
    assets = res.json()
    assert len(assets) >= 5
    types = [a["asset_type"] for a in assets]
    assert "overhead_tank" in types
    assert "pond_waterbody" in types

def test_ftk_water_test_submission_by_worker(client, worker_token):
    # Find an asset
    assets_res = client.get("/api/v1/assets?asset_type=overhead_tank")
    asset = assets_res.json()[0]
    
    test_payload = {
        "source_id": asset["id"],
        "ph": 7.4,
        "turbidity_ntu": 1.5,
        "residual_chlorine_ppm": 0.3,
        "total_dissolved_solids_ppm": 320.0,
        "coliform_bacteria": False,
        "notes": "Weekly post-chlorination FTK test"
    }
    
    res = client.post(
        "/api/v1/water-tests",
        json=test_payload,
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert res.status_code == 200
    test_result = res.json()
    assert test_result["chemical_status"] == "safe"
    assert test_result["ph"] == 7.4

def test_grievance_submission_and_resolution(client, resident_token, worker_token):
    # Submit grievance
    grv_payload = {
        "house_id": "KAR-W03-H009",
        "ward_no": 3,
        "citizen_phone": "9840112233",
        "issue_type": "tap_leak",
        "description": "Tap leaking continuously outside compound gate."
    }
    create_res = client.post("/api/v1/grievances", json=grv_payload)
    assert create_res.status_code == 200
    grv = create_res.json()
    assert grv["status"] == "pending"
    assert "ticket_no" in grv

    # Resolve grievance by worker
    update_res = client.put(
        f"/api/v1/grievances/{grv['id']}",
        json={"status": "resolved", "resolution_notes": "Replaced brass spindle washer."},
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert update_res.status_code == 200
    assert update_res.json()["status"] == "resolved"

def test_water_budget_report(client):
    res = client.get("/api/v1/reports/water-budget?financial_year=2024-2025")
    assert res.status_code == 200
    budget = res.json()
    assert budget["total_annual_demand_ml"] > 0
    assert budget["total_annual_supply_ml"] > 0
    assert len(budget["demand_breakdown"]) >= 3
    assert len(budget["supply_breakdown"]) >= 3

def test_gram_sabha_summary_report(client):
    res = client.get("/api/v1/reports/gram-sabha-summary?gp_id=1")
    assert res.status_code == 200
    summary = res.json()
    assert summary["panchayat_name"] == "Karasangal Gram Panchayat"
    assert summary["star_rating"] in [1, 2, 3, 4, 5]
    assert len(summary["indicators"]) == 10

def test_health_endpoints(client):
    res1 = client.get("/health")
    assert res1.status_code == 200
    assert res1.json()["status"] == "ok"

    res2 = client.get("/api/v1/health")
    assert res2.status_code == 200
    assert res2.json()["status"] == "ok"
