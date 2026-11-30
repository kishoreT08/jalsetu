def test_get_10_indicators_trilingual(client):
    res = client.get("/api/v1/indicators")
    assert res.status_code == 200
    indicators = res.json()
    assert len(indicators) == 10
    codes = [i["code"] for i in indicators]
    for n in range(1, 11):
        assert f"IND_{str(n).zfill(2)}" in codes
    
    # Verify trilingual names in English, Tamil, and Hindi
    for ind in indicators:
        assert ind["name_en"], f"Missing English name for {ind['code']}"
        assert ind["name_ta"], f"Missing Tamil name for {ind['code']}"
        assert ind["name_hi"], f"Missing Hindi name for {ind['code']}"
        assert ind["default_weight"] > 0
        assert ind["current_weight"] > 0

def test_get_current_metrics(client):
    res = client.get("/api/v1/indicators/metrics?gp_id=1")
    assert res.status_code == 200
    metrics = res.json()
    assert len(metrics) == 10
    
    # Check households tap metric (IND_02)
    tap_metric = next(m for m in metrics if m["indicator_code"] == "IND_02")
    assert tap_metric["numerator_value"] == 890.0
    assert tap_metric["denominator_value"] == 950.0
    assert tap_metric["raw_value"] == 93.68

def test_update_metric_by_officer(client, officer_token):
    # Fetch IND_04 (Water bodies desilted)
    res = client.get("/api/v1/indicators/metrics?gp_id=1")
    ind_04 = next(m for m in res.json() if m["indicator_code"] == "IND_04")
    
    # Update numerator to 4 (out of 4)
    update_res = client.put(
        f"/api/v1/indicators/metrics/{ind_04['id']}",
        json={"numerator_value": 4.0, "remarks": "Mettu Theru cattle pond desiltation completed under MGNREGS."},
        headers={"Authorization": f"Bearer {officer_token}"}
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["numerator_value"] == 4.0
    assert updated["raw_value"] == 100.0 # 4 / 4 * 100

def test_update_metric_forbidden_for_resident(client, resident_token):
    res = client.get("/api/v1/indicators/metrics?gp_id=1")
    ind_04 = next(m for m in res.json() if m["indicator_code"] == "IND_04")
    
    update_res = client.put(
        f"/api/v1/indicators/metrics/{ind_04['id']}",
        json={"numerator_value": 4.0},
        headers={"Authorization": f"Bearer {resident_token}"}
    )
    assert update_res.status_code == 403

def test_configurable_scoring_weights(client, admin_token):
    # Admin modifies weights
    res = client.put(
        "/api/v1/indicators/weights",
        json={
            "weights": [
                {"indicator_code": "IND_01", "weight": 12.0},
                {"indicator_code": "IND_02", "weight": 18.0}
            ],
            "reason": "District Collector revised priority for tap connections"
        },
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert res.status_code == 200
    
    # Verify new weights reflected in score
    score_res = client.get("/api/v1/indicators/score?gp_id=1")
    assert score_res.status_code == 200
    score_data = score_res.json()
    assert score_data["total_score"] > 0
    assert score_data["star_rating"] in [1, 2, 3, 4, 5]

def test_indicator_history_trail(client):
    res = client.get("/api/v1/indicators/history/IND_02")
    assert res.status_code == 200
    history = res.json()
    assert len(history) >= 1
    assert history[0]["new_score"] > 0
    assert history[0]["new_status"] in ["excellent", "good", "needs_improvement", "critical"]
