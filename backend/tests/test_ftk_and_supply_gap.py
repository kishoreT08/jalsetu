import pytest
from fastapi.testclient import TestClient

def test_ftk_100_percent_progress_bar(client: TestClient):
    response = client.get("/api/v1/water-tests/progress-100")
    assert response.status_code == 200
    data = response.json()
    assert "total_functional_sources" in data
    assert "tested_sources_in_cycle" in data
    assert "testing_progress_percent" in data
    assert "target_percent" in data
    assert data["target_percent"] == 100.0
    assert "cycle_name" in data
    assert "cycle_end_date" in data
    assert "days_remaining_in_cycle" in data


def test_sources_testing_status(client: TestClient):
    response = client.get("/api/v1/water-tests/sources-status")
    assert response.status_code == 200
    sources = response.json()
    assert len(sources) >= 5
    for s in sources:
        assert "source_code" in s
        assert "water_quality_status" in s
        assert "next_due_date" in s
        assert "is_overdue" in s


def test_unsafe_reading_triggers_automatic_alert_and_resolution(
    client: TestClient,
    worker_token: str,
    officer_token: str
):
    headers_worker = {"Authorization": f"Bearer {worker_token}"}
    headers_officer = {"Authorization": f"Bearer {officer_token}"}

    # 1. Log a test with positive coliform (severe contamination)
    payload_unsafe = {
        "source_id": 1,
        "ph": 7.2,
        "turbidity_ntu": 8.5, # > 5.0
        "residual_chlorine_ppm": 0.05, # < 0.2
        "total_dissolved_solids_ppm": 420.0,
        "coliform_bacteria": True, # Contaminated!
        "notes": "Emergency test: water appears discolored, coliform strip turned black"
    }

    resp = client.post("/api/v1/water-tests", json=payload_unsafe, headers=headers_worker)
    assert resp.status_code == 200
    test_result = resp.json()
    assert test_result["overall_safe"] is False
    assert test_result["chemical_status"] == "unsafe"

    # 2. Check that Water Quality Alert was automatically generated
    alerts_resp = client.get("/api/v1/water-tests/alerts?is_resolved=false")
    assert alerts_resp.status_code == 200
    active_alerts = alerts_resp.json()
    assert len(active_alerts) > 0
    coliform_alert = next((a for a in active_alerts if a["alert_type"] == "coliform_contamination" and a["source_id"] == 1), None)
    assert coliform_alert is not None
    assert coliform_alert["severity"] == "critical"
    assert "boil-water advisory" in coliform_alert["remedial_action"].lower()

    # 3. Officer resolves the alert with remedial proof notes
    resolve_payload = {
        "action_taken": "super_chlorination",
        "resolution_notes": "Added 500g bleaching powder (5 ppm) to Main OHT. Pipe lines flushed. Retest negative for coliform.",
        "retest_scheduled": True
    }
    resolve_resp = client.post(
        f"/api/v1/water-tests/alerts/{coliform_alert['id']}/resolve",
        json=resolve_payload,
        headers=headers_officer
    )
    assert resolve_resp.status_code == 200
    resolved_data = resolve_resp.json()
    assert resolved_data["is_resolved"] is True
    assert "SUPER_CHLORINATION" in resolved_data["resolution_notes"]


def test_testing_reminders_dispatch(client: TestClient, officer_token: str):
    headers = {"Authorization": f"Bearer {officer_token}"}
    payload = {
        "source_id": 1,
        "reminder_type": "routine_bi_weekly",
        "recipient_name": "S. Selvam (Pump Operator)",
        "recipient_phone": "+919840234567",
        "channel": "whatsapp_stub"
    }
    resp = client.post("/api/v1/water-tests/reminders/send", json=payload, headers=headers)
    assert resp.status_code == 200
    reminder = resp.json()
    assert reminder["status"] == "dispatched"
    assert "JalSetu Reminder" in reminder["message"]

    # Verify listing
    list_resp = client.get("/api/v1/water-tests/reminders")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) > 0


def test_daily_supply_verification_web_one_tap(client: TestClient):
    # Resident 1-tap: "Did water come today?" -> YES
    payload_yes = {
        "house_id_str": "KAR-W01-H001",
        "water_received": True,
        "supply_hours": 2.5,
        "pressure_rating": "good",
        "channel": "web",
        "notes": "Good flow this morning"
    }
    resp_yes = client.post("/api/v1/supply-checks/verify", json=payload_yes)
    assert resp_yes.status_code == 200
    data_yes = resp_yes.json()
    assert data_yes["water_received"] is True
    assert data_yes["supply_hours"] == 2.5
    assert data_yes["house_id_str"] == "KAR-W01-H001"

    # Resident 1-tap: "Did water come today?" -> NO
    payload_no = {
        "house_id_str": "KAR-W04-H040",
        "water_received": False,
        "supply_hours": 0.0,
        "pressure_rating": "zero",
        "channel": "web",
        "notes": "No water in tap today"
    }
    resp_no = client.post("/api/v1/supply-checks/verify", json=payload_no)
    assert resp_no.status_code == 200
    data_no = resp_no.json()
    assert data_no["water_received"] is False
    assert data_no["pressure_rating"] == "zero"


def test_whatsapp_supply_verification_stub(client: TestClient):
    # Test positive WhatsApp inbound stub: 'YES KAR-W02-H014 3.0hrs'
    stub_yes = {
        "sender_phone": "+919840123456",
        "message_text": "YES KAR-W02-H014 3.0hrs"
    }
    resp = client.post("/api/v1/supply-checks/whatsapp-stub", json=stub_yes)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "processed"
    assert data["parsed_house_id"] == "KAR-W02-H014"
    assert data["water_received"] is True
    assert "Water Received ✅" in data["reply_message"]

    # Test negative WhatsApp inbound stub: 'NO KAR-W04-H022 zero pressure'
    stub_no = {
        "sender_phone": "+919840998877",
        "message_text": "NO KAR-W04-H022 zero pressure"
    }
    resp_no = client.post("/api/v1/supply-checks/whatsapp-stub", json=stub_no)
    assert resp_no.status_code == 200
    data_no = resp_no.json()
    assert data_no["status"] == "processed"
    assert data_no["parsed_house_id"] == "KAR-W04-H022"
    assert data_no["water_received"] is False
    assert "NO WATER SUPPLY" in data_no["reply_message"]


def test_coverage_gap_view(client: TestClient):
    # Fetch coverage gap analysis comparing official tap connections vs verified supply
    resp = client.get("/api/v1/supply-checks/coverage-gap")
    assert resp.status_code == 200
    data = resp.json()
    assert "official_coverage_percent" in data
    assert "verified_supply_percent" in data
    assert "reliability_gap_percent" in data
    assert data["official_coverage_percent"] >= 90.0 # ~90-95%
    assert len(data["ward_breakdown"]) == 6 # Wards 1 to 6
    assert "dry_households_attention_list" in data
    assert len(data["dry_households_attention_list"]) > 0
