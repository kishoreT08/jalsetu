"""
Security, Rate Limiting, Input Validation & Role-Based Access Control (RBAC) Test Suite.
Validates security posture across all 4 roles:
- resident (villager)
- field_worker (Jal Bandhu)
- panchayat_officer (Panchayat Secretary)
- admin (BDO Kundrathur)
"""

import pytest
from app.core.rate_limiter import rate_limiter

# ==============================================================================
# 1. RATE LIMITING TESTS
# ==============================================================================
def test_rate_limiting_enforcement(client):
    """Verifies that exceeding the rate limit triggers 429 Too Many Requests with Retry-After header."""
    rate_limiter.requests.clear()
    endpoint = "/api/v1/auth/login"
    
    # 10 calls should succeed or fail with 400/401 (not 429)
    for _ in range(10):
        res = client.post(endpoint, json={"username": "fake", "password": "bad"})
        assert res.status_code != 429

    # 11th call must trigger 429
    res_limited = client.post(endpoint, json={"username": "fake", "password": "bad"})
    assert res_limited.status_code == 429
    assert "Rate limit exceeded" in res_limited.json()["detail"]
    assert "Retry-After" in res_limited.headers

    # Reset limiter for subsequent tests
    rate_limiter.requests.clear()


# ==============================================================================
# 2. INPUT VALIDATION & SANITIZATION TESTS
# ==============================================================================
def test_input_sanitization_xss_prevention(client):
    """Verifies that harmful HTML/JS script tags are stripped/escaped from grievance descriptions."""
    xss_payload = {
        "house_id": "KAR-W01-H001",
        "ward_no": 1,
        "citizen_phone": "9840123456",
        "description": "<script>alert('XSS_ATTACK')</script>Broken pipeline leaking on road"
    }
    res = client.post("/api/v1/grievances", json=xss_payload, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 200
    data = res.json()
    assert "<script>" not in data["description"]
    assert "alert('XSS_ATTACK')" not in data["description"]
    assert "Broken pipeline leaking on road" in data["description"]

def test_input_validation_invalid_ward_rejected(client):
    """Verifies that ward numbers outside 1-6 are rejected with 400 Bad Request."""
    invalid_payload = {
        "house_id": "KAR-W01-H001",
        "ward_no": 99,
        "citizen_phone": "9840123456",
        "description": "Valid problem description"
    }
    res = client.post("/api/v1/grievances", json=invalid_payload, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 400
    assert "Ward number must be between 1 and 6" in res.json()["detail"]

def test_input_validation_out_of_bounds_coordinates(client):
    """Verifies that coordinates far outside Tamil Nadu bounds are rejected."""
    out_of_bounds_payload = {
        "house_id": "KAR-W01-H001",
        "ward_no": 1,
        "citizen_phone": "9840123456",
        "description": "Valid problem description",
        "latitude": 85.0, # Arctic Ocean
        "longitude": -40.0
    }
    res = client.post("/api/v1/grievances", json=out_of_bounds_payload, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert res.status_code == 400
    assert "Coordinates outside valid geographic boundary" in res.json()["detail"]


# ==============================================================================
# 3. RBAC TESTS ACROSS ALL 4 ROLES
# ==============================================================================
def test_resident_rbac_restrictions(client, resident_token):
    """
    Residents cannot:
    1. Enter indicator data
    2. Approve tasks
    3. Update water tariff
    4. Access audit logs
    """
    headers = {"Authorization": f"Bearer {resident_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # 1. Cannot enter indicator data
    res1 = client.post("/api/v1/indicators/data-entry", json={"indicator_code": "IND_01", "numerator_value": 80.0, "denominator_value": 100.0}, headers=headers)
    assert res1.status_code == 403

    # 2. Cannot approve/review tasks
    res2 = client.post("/api/v1/tasks/1/approve", json={"review_notes": "hacked"}, headers=headers)
    assert res2.status_code == 403

    # 3. Cannot update tariff
    res3 = client.put("/api/v1/billing/tariff", json={"monthly_flat_rate": 500.0}, headers=headers)
    assert res3.status_code == 403

    # 4. Cannot access audit logs
    res4 = client.get("/api/v1/audit", headers=headers)
    assert res4.status_code == 403

def test_field_worker_rbac_permissions(client, worker_token):
    """
    Field Workers:
    1. CANNOT enter indicator data (authority only)
    2. CAN upload evidence
    3. CANNOT approve tasks (must be done by officer)
    4. CANNOT change indicator scoring weights
    """
    headers = {"Authorization": f"Bearer {worker_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # 1. CANNOT enter indicator data
    res1 = client.post("/api/v1/indicators/data-entry", json={"indicator_code": "IND_03", "numerator_value": 8.0, "denominator_value": 8.0, "remarks": "Worker field update"}, headers=headers)
    assert res1.status_code == 403

    # 2. CANNOT review/approve tasks
    res2 = client.post("/api/v1/tasks/1/approve", json={"review_notes": "Worker trying to approve own task"}, headers=headers)
    assert res2.status_code == 403

    # 3. CANNOT change scoring weights
    res3 = client.put("/api/v1/indicators/weights", json={"weights": [{"indicator_code": "IND_01", "weight": 20.0}], "reason": "worker test"}, headers=headers)
    assert res3.status_code == 403

def test_officer_and_admin_rbac_permissions(client, officer_token, admin_token):
    """
    Officers and Admins:
    1. CAN update tariff
    2. CAN access audit logs
    3. Admin CAN change scoring weights
    """
    off_headers = {"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"}
    adm_headers = {"Authorization": f"Bearer {admin_token}", "X-Test-Bypass-Rate-Limit": "true"}

    # Officer can update tariff
    res_t = client.put("/api/v1/billing/tariff", json={"monthly_flat_rate": 60.0, "annual_supply_cost": 540000.0}, headers=off_headers)
    assert res_t.status_code == 200

    # Officer can access audit logs
    res_a = client.get("/api/v1/audit", headers=off_headers)
    assert res_a.status_code == 200

    # Admin can change scoring weights
    res_w = client.put("/api/v1/indicators/weights", json={"weights": [{"indicator_code": "IND_01", "weight": 12.0}], "reason": "BDO update"}, headers=adm_headers)
    assert res_w.status_code == 200
