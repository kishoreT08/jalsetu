def test_field_worker_can_enter_indicator_data(client, worker_token):
    """Field Worker (Jal Bandhu / Pump Operator) must be permitted to record indicator data."""
    # Fetch current metrics
    res = client.get("/api/v1/indicators/metrics?gp_id=1")
    assert res.status_code == 200
    metrics = res.json()
    ind_02 = next(m for m in metrics if m["indicator_code"] == "IND_02")
    
    # Field worker updates tap connection count to 898 (out of 950)
    update_res = client.put(
        f"/api/v1/indicators/metrics/{ind_02['id']}",
        json={
            "numerator_value": 898.0,
            "denominator_value": 950.0,
            "remarks": "Field inspection verified 5 new FHTC tap connections in Ward 2."
        },
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["numerator_value"] == 898.0
    assert updated["raw_value"] == round((898.0 / 950.0) * 100, 2)
    assert updated["recorded_by_name"] is not None

def test_field_worker_direct_data_entry_by_code(client, worker_token):
    """Field worker can use the /data-entry endpoint directly with indicator_code."""
    res = client.post(
        "/api/v1/indicators/data-entry",
        json={
            "indicator_code": "IND_03",
            "numerator_value": 8.0,
            "denominator_value": 8.0,
            "remarks": "RWH installed at Primary Health Sub-Centre. 100% public buildings achieved."
        },
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["indicator_code"] == "IND_03"
    assert data["numerator_value"] == 8.0
    assert data["raw_value"] == 100.0

def test_resident_cannot_enter_indicator_data(client, resident_token):
    """Residents must be strictly forbidden (403) from mutating indicator metrics."""
    res = client.post(
        "/api/v1/indicators/data-entry",
        json={
            "indicator_code": "IND_01",
            "numerator_value": 50.0
        },
        headers={"Authorization": f"Bearer {resident_token}"}
    )
    assert res.status_code == 403

def test_geotagged_evidence_upload_by_field_worker(client, worker_token):
    """Field worker uploads evidence with GPS coordinates and timestamp."""
    payload = {
        "indicator_code": "IND_03",
        "title": "Anganwadi Center 2 RWH Filter Chamber Photo",
        "evidence_type": "geo_tagged_image",
        "file_url": "/evidence/karasangal_anganwadi_rwh_photo.jpg",
        "latitude": 12.9168,
        "longitude": 80.0475
    }

    res = client.post(
        "/api/v1/evidence",
        json=payload,
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert res.status_code == 200
    evidence = res.json()
    assert evidence["title"] == payload["title"]
    assert evidence["latitude"] == 12.9168
    assert evidence["longitude"] == 80.0475
    assert evidence["created_at"] is not None
    assert evidence["indicator_code"] == "IND_03"
    assert evidence["is_verified"] is False # Pending officer verification

def test_resident_cannot_upload_evidence(client, resident_token):
    """Residents cannot upload official statutory indicator evidence (403)."""
    payload = {
        "indicator_code": "IND_04",
        "title": "Unauthorized lake photo",
        "evidence_type": "photo",
        "latitude": 12.9157,
        "longitude": 80.0463
    }
    res = client.post(
        "/api/v1/evidence",
        json=payload,
        headers={"Authorization": f"Bearer {resident_token}"}
    )
    assert res.status_code == 403

def test_evidence_verification_by_officer(client, worker_token, officer_token):
    """Panchayat Officer can verify evidence, but field workers cannot verify."""
    # Worker uploads
    upload_res = client.post(
        "/api/v1/evidence",
        json={
            "indicator_code": "IND_05",
            "title": "Pre-monsoon FTK test log register",
            "evidence_type": "test_certificate",
            "latitude": 12.9157,
            "longitude": 80.0463
        },
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert upload_res.status_code == 200
    evidence_id = upload_res.json()["id"]

    # Worker tries to verify (should fail with 403)
    worker_verify_res = client.put(
        f"/api/v1/evidence/{evidence_id}/verify",
        headers={"Authorization": f"Bearer {worker_token}"}
    )
    assert worker_verify_res.status_code == 403

    # Officer verifies (should succeed)
    officer_verify_res = client.put(
        f"/api/v1/evidence/{evidence_id}/verify",
        headers={"Authorization": f"Bearer {officer_token}"}
    )
    assert officer_verify_res.status_code == 200
    verified = officer_verify_res.json()
    assert verified["is_verified"] is True
    assert verified["verified_at"] is not None
