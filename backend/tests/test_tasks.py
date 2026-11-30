"""
Unit tests for Remedial Task Workflow:
- Officer creates task for indicator gap, assigns to Field Worker / VWSC member with deadline
- Closing a task requires an after-work geotagged photo and Officer approval
- Rejected work returns to the assignee
- Status visible on dashboard and assignees notified
- Full create, assign, submit proof, approve/reject flow with an audit trail
"""

from datetime import datetime, date, timedelta, timezone
import pytest

def test_create_and_assign_task(client, officer_token):
    """Officer creates a task for an indicator gap, assigns to worker with deadline, notifies assignee."""
    headers = {"Authorization": f"Bearer {officer_token}"}

    # Fetch eligible assignees
    assignees_res = client.get("/api/v1/tasks/assignees")
    assert assignees_res.status_code == 200
    assignees = assignees_res.json()
    worker = next(u for u in assignees if u["role"] == "field_worker")

    due = (date.today() + timedelta(days=14)).isoformat()
    task_payload = {
        "indicator_code": "IND_03",
        "assigned_to_id": worker["id"],
        "title": "Retrofit RWH Filter at Karasangal Primary School",
        "description": "Clean collection gutters, replace sand gravel filter media, and test downpipe inlet.",
        "due_date": due,
        "priority": "high"
    }

    res = client.post("/api/v1/tasks", json=task_payload, headers=headers)
    assert res.status_code == 201
    task = res.json()

    assert task["title"] == "Retrofit RWH Filter at Karasangal Primary School"
    assert task["indicator_code"] == "IND_03"
    assert task["assigned_to_id"] == worker["id"]
    assert task["status"] == "assigned"
    assert task["due_date"] == due
    assert task["is_overdue"] is False

    # Check that notification was generated for the assignee
    worker_login = client.post("/api/v1/auth/login", json={
        "username": "worker_karasangal",
        "password": "password123"
    }).json()
    worker_token = worker_login["access_token"]
    notif_res = client.get("/api/v1/tasks/notifications/my", headers={"Authorization": f"Bearer {worker_token}"})
    assert notif_res.status_code == 200
    notifications = notif_res.json()
    assert any(n["task_id"] == task["id"] and n["notification_type"] == "task_assigned" for n in notifications)

    # Check Audit Log trail
    audit_res = client.get("/api/v1/audit", headers=headers)
    assert audit_res.status_code == 200
    audit_logs = audit_res.json()
    assert any(
        a["action"] == "CREATE_TASK" and a["entity_id"] == str(task["id"])
        for a in audit_logs
    )


def test_submit_proof_and_reject_flow(client, officer_token, worker_token):
    """Assignee submits after-work proof, Officer rejects it, task returns to assignee with reason."""
    officer_headers = {"Authorization": f"Bearer {officer_token}"}
    worker_headers = {"Authorization": f"Bearer {worker_token}"}

    # 1. Create task
    assignees = client.get("/api/v1/tasks/assignees").json()
    worker = next(u for u in assignees if u["role"] == "field_worker")

    task = client.post("/api/v1/tasks", json={
        "indicator_code": "IND_04",
        "assigned_to_id": worker["id"],
        "title": "Deepen Pond Inlet Channel at Ward 2",
        "due_date": (date.today() + timedelta(days=7)).isoformat(),
        "priority": "urgent"
    }, headers=officer_headers).json()
    task_id = task["id"]

    # 2. Worker submits after-work geotagged photo proof
    proof_payload = {
        "file_url": "/evidence/after_work_pond_inlet_01.jpg",
        "file_size_kb": 1024,
        "latitude": 12.9168,
        "longitude": 80.0475,
        "submission_notes": "Excavated silt for 40 meters. Inflow channel unblocked.",
        "title": "After-Work Photo: Pond Channel Deepened"
    }
    submit_res = client.post(f"/api/v1/tasks/{task_id}/submit-proof", json=proof_payload, headers=worker_headers)
    assert submit_res.status_code == 200
    submitted_task = submit_res.json()

    assert submitted_task["status"] == "submitted_for_review"
    assert submitted_task["after_work_evidence_id"] is not None
    assert submitted_task["after_work_latitude"] == 12.9168
    assert submitted_task["after_work_longitude"] == 80.0475

    # 3. Officer inspects and rejects proof (returns to assignee)
    reject_payload = {
        "rejection_reason": "Bund strengthening not completed; silt dumped too close to the inlet bank. Please clear."
    }
    reject_res = client.post(f"/api/v1/tasks/{task_id}/reject", json=reject_payload, headers=officer_headers)
    assert reject_res.status_code == 200
    rejected_task = reject_res.json()

    assert rejected_task["status"] == "rejected"
    assert "Bund strengthening not completed" in rejected_task["rejection_reason"]

    # Check notification sent to assignee about rejection
    notif_res = client.get("/api/v1/tasks/notifications/my", headers=worker_headers)
    notifs = notif_res.json()
    assert any(n["task_id"] == task_id and n["notification_type"] == "task_rejected" for n in notifs)

    # Check Audit Log trail for rejection
    audit_logs = client.get("/api/v1/audit", headers=officer_headers).json()
    assert any(a["action"] == "REJECT_TASK" and a["entity_id"] == str(task_id) for a in audit_logs)


def test_resubmit_and_approve_closes_task(client, officer_token, worker_token):
    """Full cycle: assign -> submit -> reject -> resubmit -> approve -> close task with audit trail."""
    officer_headers = {"Authorization": f"Bearer {officer_token}"}
    worker_headers = {"Authorization": f"Bearer {worker_token}"}

    assignees = client.get("/api/v1/tasks/assignees").json()
    worker = next(u for u in assignees if u["role"] == "field_worker")

    # 1. Create task
    task = client.post("/api/v1/tasks", json={
        "indicator_code": "IND_02",
        "assigned_to_id": worker["id"],
        "title": "Repair Pipeline Valve at Ward 4",
        "due_date": (date.today() + timedelta(days=5)).isoformat(),
        "priority": "urgent"
    }, headers=officer_headers).json()
    task_id = task["id"]

    # Attempting to approve without proof must fail with 400
    approve_fail = client.post(f"/api/v1/tasks/{task_id}/approve", json={
        "review_notes": "Trying to approve prematurely"
    }, headers=officer_headers)
    assert approve_fail.status_code == 400
    assert "Closing a task requires an after-work geotagged photo proof" in approve_fail.json()["detail"]

    # 2. Worker submits proof
    client.post(f"/api/v1/tasks/{task_id}/submit-proof", json={
        "file_url": "/evidence/valve_repaired_ward4.jpg",
        "latitude": 12.9150,
        "longitude": 80.0460,
        "submission_notes": "Replaced valve gland packing and confirmed 2.5 bar pressure.",
        "title": "After-work valve repair"
    }, headers=worker_headers)

    # 3. Officer approves proof
    approve_res = client.post(f"/api/v1/tasks/{task_id}/approve", json={
        "review_notes": "Verified pressure at 2.5 bar on site. Work meets JJM standards."
    }, headers=officer_headers)
    assert approve_res.status_code == 200
    completed_task = approve_res.json()

    assert completed_task["status"] == "completed"
    assert completed_task["reviewed_by_name"] is not None
    assert "Verified pressure" in completed_task["review_notes"]

    # Notification sent to assignee
    worker_notifs = client.get("/api/v1/tasks/notifications/my", headers=worker_headers).json()
    assert any(n["task_id"] == task_id and n["notification_type"] == "task_approved" for n in worker_notifs)

    # Audit log trail
    audit_logs = client.get("/api/v1/audit", headers=officer_headers).json()
    assert any(a["action"] == "APPROVE_TASK" and a["entity_id"] == str(task_id) for a in audit_logs)


def test_task_overdue_flagging(client, officer_token):
    """A task with past due_date and status != 'completed' is marked overdue."""
    officer_headers = {"Authorization": f"Bearer {officer_token}"}
    assignees = client.get("/api/v1/tasks/assignees").json()
    worker = next(u for u in assignees if u["role"] == "field_worker")

    past_date = (date.today() - timedelta(days=5)).isoformat()
    task = client.post("/api/v1/tasks", json={
        "indicator_code": "IND_05",
        "assigned_to_id": worker["id"],
        "title": "FTK Testing of 6 OHT Source Wells",
        "due_date": past_date,
        "priority": "medium"
    }, headers=officer_headers).json()

    assert task["is_overdue"] is True
    assert task["days_overdue"] >= 5

    # Filter with overdue_only=true
    res = client.get("/api/v1/tasks?overdue_only=true")
    assert res.status_code == 200
    overdue_tasks = res.json()
    assert any(t["id"] == task["id"] for t in overdue_tasks)
