def test_demo_users_endpoint(client):
    res = client.get("/api/v1/auth/demo-users")
    assert res.status_code == 200
    roles = [u["role"] for u in res.json()]
    assert "resident" in roles
    assert "field_worker" in roles
    assert "panchayat_officer" in roles
    assert "admin" in roles

def test_login_success(client):
    res = client.post("/api/v1/auth/login", json={
        "username": "officer_karasangal",
        "password": "password123"
    })
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["role"] == "panchayat_officer"

def test_login_invalid_password(client):
    res = client.post("/api/v1/auth/login", json={
        "username": "officer_karasangal",
        "password": "wrongpassword"
    })
    assert res.status_code == 401

def test_get_current_user(client, officer_token):
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {officer_token}"})
    assert res.status_code == 200
    assert res.json()["username"] == "officer_karasangal"
