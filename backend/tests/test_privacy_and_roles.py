def test_public_view_masks_resident_names(client):
    """Anonymous/Public visitors must see house IDs, but resident names must be strictly masked."""
    res = client.get("/api/v1/households")
    assert res.status_code == 200
    households = res.json()
    assert len(households) > 0
    for h in households:
        assert h["is_name_masked"] is True
        assert "*" in h["resident_name"] # e.g. K. M*****n

def test_resident_view_masks_names(client, resident_token):
    """Resident role users still see masked names for privacy."""
    res = client.get("/api/v1/households", headers={"Authorization": f"Bearer {resident_token}"})
    assert res.status_code == 200
    households = res.json()
    first = households[0]
    assert first["is_name_masked"] is True
    assert "*" in first["resident_name"]

def test_officer_view_reveals_unmasked_names(client, officer_token):
    """Panchayat Officers have legitimate administrative duty to see citizen names."""
    res = client.get("/api/v1/households", headers={"Authorization": f"Bearer {officer_token}"})
    assert res.status_code == 200
    households = res.json()
    first = households[0]
    assert first["is_name_masked"] is False
    assert "*" not in first["resident_name"] # Real name revealed
    assert first["resident_name"] == "K. Murugan"

def test_admin_view_reveals_unmasked_names(client, admin_token):
    """Admins also see unmasked names."""
    res = client.get("/api/v1/households", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    households = res.json()
    first = households[0]
    assert first["is_name_masked"] is False

def test_audit_log_records_changes(client, officer_token):
    """Every administrative change must be recorded in the immutable audit log table."""
    audit_res = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {officer_token}"})
    assert audit_res.status_code == 200
    logs = audit_res.json()
    assert len(logs) > 0
    actions = [l["action"] for l in logs]
    assert any(a in actions for a in ["SEED_DATABASE", "UPDATE_METRIC", "UPDATE_WEIGHTS"])

def test_audit_log_forbidden_for_resident(client, resident_token):
    res = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {resident_token}"})
    assert res.status_code == 403
