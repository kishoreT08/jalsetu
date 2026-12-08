import json
from app.core.database import SessionLocal
from app.models.models import Household, AuditLog, AIFeedback


def test_phase9c_fix_first_returns_data_used_and_cards(client, officer_token):
    res = client.post(
        "/api/ai/chat",
        headers={"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"},
        json={"message": "What should we fix first?", "history": []},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["data_used"], "Expected non-empty data_used list"
    assert any(c.get("type") == "data_card" for c in body.get("cards", [])), "Expected a priority gaps data_card"
    assert "IND_" in body["reply"]


def test_phase9c_multilingual_tamil_and_hindi_replies(client):
    ta_res = client.post(
        "/api/ai/chat",
        headers={"X-Test-Bypass-Rate-Limit": "true"},
        json={"message": "நமது கிராமத்தின் மதிப்பெண் மற்றும் குறைகள் என்ன?", "history": []},
    )
    assert ta_res.status_code == 200
    ta_body = ta_res.json()
    assert ta_body["language"] == "ta"
    assert any("\u0B80" <= ch <= "\u0BFF" for ch in ta_body["reply"])

    hi_res = client.post(
        "/api/ai/chat",
        headers={"X-Test-Bypass-Rate-Limit": "true"},
        json={"message": "हमारे गांव का स्कोर और सुधार के लिए सबसे पहले क्या करें?", "history": []},
    )
    assert hi_res.status_code == 200
    hi_body = hi_res.json()
    assert hi_body["language"] == "hi"
    assert any("\u0900" <= ch <= "\u097F" for ch in hi_body["reply"])


def test_phase9c_officer_tap_confirm_with_edit_and_resident_refusal(client, officer_token, resident_token):
    # Resident cannot update tap status
    r_res = client.post(
        "/api/ai/chat",
        headers={"Authorization": f"Bearer {resident_token}", "X-Test-Bypass-Rate-Limit": "true"},
        json={"message": "Set tap status for KAR-W01-H001 to non_functional", "history": []},
    )
    assert r_res.status_code == 200
    assert r_res.json()["permission_denied"] is True
    assert r_res.json()["proposed_actions"] == []

    # Officer receives a Confirm Card proposal even in deterministic fallback
    o_res = client.post(
        "/api/ai/chat",
        headers={"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"},
        json={"message": "Update tap status for KAR-W01-H001 to functional", "history": []},
    )
    assert o_res.status_code == 200
    actions = o_res.json()["proposed_actions"]
    assert len(actions) == 1
    action_id = actions[0]["action_id"]

    # Officer edits supply_hours during Confirm / Apply
    conf_res = client.post(
        f"/api/ai/actions/{action_id}/confirm",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"override_payload": {"status": "functional", "supply_hours": 4.5}},
    )
    assert conf_res.status_code == 200
    assert conf_res.json()["status"] == "confirmed"
    assert conf_res.json()["after"]["daily_supply_hours"] == 4.5

    db = SessionLocal()
    try:
        hh = db.query(Household).filter(Household.house_id == "KAR-W01-H001").first()
        assert hh.tap_functional is True
        assert hh.daily_supply_hours == 4.5
        audit = db.query(AuditLog).filter(AuditLog.entity_id == "KAR-W01-H001").order_by(AuditLog.id.desc()).first()
        assert audit is not None
        assert audit.new_values.get("source") == "ai_assistant"
    finally:
        db.close()


def test_phase9c_stream_and_feedback(client, officer_token):
    stream_res = client.post(
        "/api/ai/chat/stream",
        headers={"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"},
        json={"message": "Prepare a water budget", "history": []},
    )
    assert stream_res.status_code == 200
    lines = [json.loads(ln) for ln in stream_res.text.strip().splitlines() if ln.strip()]
    assert any(ev["type"] == "chunk" for ev in lines)
    done = [ev for ev in lines if ev["type"] == "done"]
    assert len(done) == 1
    assert any(c.get("type") == "data_card" for c in done[0]["payload"]["cards"])

    fb_res = client.post(
        "/api/ai/feedback",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={
            "rating": "up",
            "language": "en",
            "message_excerpt": "Prepare a water budget",
            "reply_excerpt": "Water Budget Scenarios",
        },
    )
    assert fb_res.status_code == 200
    assert fb_res.json()["status"] == "recorded"

    db = SessionLocal()
    try:
        row = db.query(AIFeedback).filter(AIFeedback.id == fb_res.json()["id"]).first()
        assert row is not None
        assert row.rating == "up"
    finally:
        db.close()
