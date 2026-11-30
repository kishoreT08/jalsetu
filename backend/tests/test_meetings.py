"""
Unit tests for Gram Sabha Meetings & Public Decision Tracker
Acceptance Criteria:
- For each Gram Sabha meeting, create an agenda covering all 10 indicators.
- Record discussion notes, decisions, responsible person, deadline, and a status pipeline (Not discussed, Discussed, Decided, In progress, Done).
- Link every decision to its indicator.
- Carry unfinished decisions into the next meeting.
- Show a public decision-tracker page.
- Acceptance: a meeting is created, decisions are tracked across two meetings, overdue items are flagged.
"""

from datetime import datetime, date, timedelta, timezone
import pytest

def test_seeded_meetings_and_decisions(client):
    """Verify seeded meetings cover all 10 indicators across both meetings."""
    res = client.get("/api/v1/meetings")
    assert res.status_code == 200
    meetings = res.json()
    assert len(meetings) >= 2

    # Check meeting 1 details
    m1 = client.get(f"/api/v1/meetings/{meetings[1]['id']}").json()
    assert m1["total_decisions_count"] == 10
    # Every indicator from 1 to 10 is present
    indicator_nums = {d["indicator_number"] for d in m1["decisions"]}
    assert indicator_nums == set(range(1, 11))

    # Check meeting 2 details (has carried over decisions)
    m2 = client.get(f"/api/v1/meetings/{meetings[0]['id']}").json()
    assert m2["total_decisions_count"] == 10
    assert m2["carried_count"] > 0
    # Overdue items exist and are flagged
    assert m2["overdue_count"] > 0


def test_create_meeting_covers_all_10_indicators(client, officer_token):
    """When a new meeting is created, all 10 PAI indicators are automatically included in the agenda."""
    headers = {"Authorization": f"Bearer {officer_token}"}
    meeting_payload = {
        "title": "Gram Sabha - Winter Water Action Plan",
        "meeting_type": "gram_sabha",
        "meeting_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "location": "Panchayat Hall, Karasangal",
        "total_attendees": 150,
        "women_attendees": 75,
        "minutes_text": "Discussion on monsoon preparedness and Jal Jeevan Mission targets."
    }

    res = client.post("/api/v1/meetings", json=meeting_payload, headers=headers)
    assert res.status_code == 201
    created_meeting = res.json()

    assert created_meeting["title"] == "Gram Sabha - Winter Water Action Plan"
    assert created_meeting["total_decisions_count"] == 10

    # Ensure all 10 indicators are represented
    decisions = created_meeting["decisions"]
    assert len(decisions) == 10
    ind_codes = {d["indicator_code"] for d in decisions}
    expected_codes = {f"IND_{i:02d}" for i in range(1, 11)}
    assert ind_codes == expected_codes

    # Each decision should have a resolution number and default responsible person
    for d in decisions:
        assert d["resolution_number"] is not None
        assert d["indicator_name_en"] is not None
        assert d["agenda_topic"] is not None
        assert d["status"] in ["not_discussed", "discussed", "decided", "in_progress", "done"]


def test_update_decision_pipeline_and_overdue_flag(client, officer_token):
    """Update discussion notes, status pipeline, responsible person, and verify overdue flagging."""
    headers = {"Authorization": f"Bearer {officer_token}"}

    # Create a fresh meeting
    m_res = client.post("/api/v1/meetings", json={
        "title": "Gram Sabha - Status Pipeline Test",
        "meeting_type": "gram_sabha",
        "meeting_date": datetime.now(timezone.utc).isoformat(),
        "location": "Panchayat Hall"
    }, headers=headers)
    meeting_id = m_res.json()["id"]
    decision = m_res.json()["decisions"][0]
    decision_id = decision["id"]

    # 1. Update to "discussed" with notes
    res = client.put(f"/api/v1/meetings/decisions/{decision_id}", json={
        "status": "discussed",
        "discussion_notes": "Ward members highlighted low water pressure in Ward 4 during peak hours.",
        "responsible_person": "Assistant Engineer TNEB & Pump Operator"
    }, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "discussed"
    assert "low water pressure" in data["discussion_notes"]
    assert data["responsible_person"] == "Assistant Engineer TNEB & Pump Operator"
    assert data["is_overdue"] is False

    # 2. Update to "in_progress" with deadline in the past -> OVERDUE FLAGGED!
    past_date = (date.today() - timedelta(days=7)).isoformat()
    res = client.put(f"/api/v1/meetings/decisions/{decision_id}", json={
        "status": "in_progress",
        "deadline": past_date,
        "decision_summary": "Sanction ₹35,000 for pipeline interconnection."
    }, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "in_progress"
    assert data["is_overdue"] is True
    assert data["days_overdue"] >= 7

    # 3. Update to "done" -> OVERDUE REMOVED and marked implemented!
    res = client.put(f"/api/v1/meetings/decisions/{decision_id}", json={
        "status": "done",
        "is_implemented": True
    }, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "done"
    assert data["is_overdue"] is False
    assert data["is_implemented"] is True


def test_carryover_unfinished_decisions_across_two_meetings(client, officer_token):
    """
    Acceptance Test: Decisions are tracked across two meetings.
    Unfinished decisions in Meeting A are automatically carried over into Meeting B.
    """
    headers = {"Authorization": f"Bearer {officer_token}"}

    # Meeting A (after seeded meetings):
    meeting_a_res = client.post("/api/v1/meetings", json={
        "title": "Gram Sabha - First Session (Carryover Test)",
        "meeting_type": "gram_sabha",
        "meeting_date": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "location": "Panchayat Hall"
    }, headers=headers)
    assert meeting_a_res.status_code == 201
    meeting_a = meeting_a_res.json()
    meeting_a_id = meeting_a["id"]

    # Mark Decision for IND_01 as "done"
    ind_01_decision = next(d for d in meeting_a["decisions"] if d["indicator_code"] == "IND_01")
    client.put(f"/api/v1/meetings/decisions/{ind_01_decision['id']}", json={
        "status": "done",
        "decision_summary": "100% NRM spend target achieved.",
        "is_implemented": True
    }, headers=headers)

    # Mark Decision for IND_02 as "in_progress" with overdue deadline
    ind_02_decision = next(d for d in meeting_a["decisions"] if d["indicator_code"] == "IND_02")
    overdue_deadline = (date.today() - timedelta(days=4)).isoformat()
    client.put(f"/api/v1/meetings/decisions/{ind_02_decision['id']}", json={
        "status": "in_progress",
        "discussion_notes": "Tap connection materials delayed by supplier.",
        "decision_summary": "Complete remaining 15 household connections in Ward 6.",
        "responsible_person": "Village Plumber Murugan",
        "deadline": overdue_deadline
    }, headers=headers)

    # Mark Decision for IND_03 as "decided" with future deadline
    ind_03_decision = next(d for d in meeting_a["decisions"] if d["indicator_code"] == "IND_03")
    future_deadline = (date.today() + timedelta(days=25)).isoformat()
    client.put(f"/api/v1/meetings/decisions/{ind_03_decision['id']}", json={
        "status": "decided",
        "discussion_notes": "All 4 school buildings surveyed for rooftop RWH.",
        "decision_summary": "Issue work order for RWH filters.",
        "responsible_person": "School Headmaster & Ward 2 Member",
        "deadline": future_deadline
    }, headers=headers)

    # Now create Meeting B (subsequent meeting after Meeting A):
    meeting_b_res = client.post("/api/v1/meetings", json={
        "title": "Gram Sabha - Second Session (Follow-Up)",
        "meeting_type": "gram_sabha",
        "meeting_date": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
        "location": "Panchayat Hall"
    }, headers=headers)
    assert meeting_b_res.status_code == 201
    meeting_b = meeting_b_res.json()
    meeting_b_id = meeting_b["id"]

    # Meeting B must cover all 10 indicators!
    assert meeting_b["total_decisions_count"] == 10
    decisions_b = meeting_b["decisions"]

    # IND_01 was "done" in Meeting A -> Meeting B should NOT carry it over (fresh item, carried_from_meeting_id is None)
    b_ind_01 = next(d for d in decisions_b if d["indicator_code"] == "IND_01")
    assert b_ind_01["carried_from_meeting_id"] is None
    assert b_ind_01["status"] == "not_discussed"

    # IND_02 was "in_progress" in Meeting A -> MUST BE CARRIED OVER INTO MEETING B!
    b_ind_02 = next(d for d in decisions_b if d["indicator_code"] == "IND_02")
    assert b_ind_02["carried_from_meeting_id"] == meeting_a_id
    assert b_ind_02["status"] == "in_progress"
    assert b_ind_02["responsible_person"] == "Village Plumber Murugan"
    assert b_ind_02["deadline"] == overdue_deadline
    assert b_ind_02["is_overdue"] is True # Overdue status preserved!
    assert "Village Plumber Murugan" in b_ind_02["responsible_person"]

    # IND_03 was "decided" in Meeting A -> MUST BE CARRIED OVER INTO MEETING B!
    b_ind_03 = next(d for d in decisions_b if d["indicator_code"] == "IND_03")
    assert b_ind_03["carried_from_meeting_id"] == meeting_a_id
    assert b_ind_03["status"] == "decided"
    assert b_ind_03["responsible_person"] == "School Headmaster & Ward 2 Member"
    assert b_ind_03["is_overdue"] is False


def test_public_decision_tracker_endpoint(client):
    """
    Public Decision Tracker Page:
    Accessible publicly without auth.
    Supports filtering by indicator, status, overdue_only, search.
    """
    # 1. Unauthenticated request
    res = client.get("/api/v1/meetings/decisions/public-tracker")
    assert res.status_code == 200
    data = res.json()
    assert data["panchayat_name"] == "Karasangal Gram Panchayat"
    assert data["total_meetings"] >= 2
    assert data["total_decisions"] >= 20
    assert "status_counts" in data
    assert data["overdue_count"] > 0
    assert len(data["decisions"]) > 0

    # 2. Filter by overdue_only
    od_res = client.get("/api/v1/meetings/decisions/public-tracker?overdue_only=true")
    assert od_res.status_code == 200
    od_data = od_res.json()
    assert len(od_data["decisions"]) > 0
    for d in od_data["decisions"]:
        assert d["is_overdue"] is True
        assert d["status"] != "done"
        assert d["days_overdue"] > 0

    # 3. Filter by indicator_code
    ind_res = client.get("/api/v1/meetings/decisions/public-tracker?indicator_code=IND_03")
    assert ind_res.status_code == 200
    ind_data = ind_res.json()
    for d in ind_data["decisions"]:
        assert d["indicator_code"] == "IND_03"

    # 4. Search query
    search_res = client.get("/api/v1/meetings/decisions/public-tracker?search=desilting")
    assert search_res.status_code == 200
    search_data = search_res.json()
    assert len(search_data["decisions"]) > 0
    for d in search_data["decisions"]:
        text_corpus = f"{d['agenda_topic']} {d['discussion_notes']} {d['decision_summary']}".lower()
        assert "desilt" in text_corpus
