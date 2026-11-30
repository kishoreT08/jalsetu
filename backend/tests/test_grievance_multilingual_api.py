"""
Tests for Grievances Multilingual Classification & Routing API.
"""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_api_classify_tanglish_leakage():
    res = client.post("/api/v1/grievances/classify", json={
        "text": "main road pipe udanjuduchu fulla leak aagi thanni oduthu",
        "provider": "offline_keyword"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "leakage"
    assert data["linked_indicator_code"] == "IND_02"
    assert data["routed_officer_name"] == "S. Selvam"
    assert data["source"] == "offline_keyword"

def test_api_classify_tamil_pond_channel():
    res = client.post("/api/v1/grievances/classify", json={
        "text": "பெரிய ஏரி வரத்துக் கால்வாயில் குப்பை கொட்டப்பட்டு அடைப்பு ஏற்பட்டுள்ளது, தூர்வார வேண்டும்.",
        "provider": "offline_keyword"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "pond_channel"
    assert data["linked_indicator_code"] == "IND_04"
    assert data["routed_officer_name"] == "R. Karpagam"

def test_api_classify_hindi_billing():
    res = client.post("/api/v1/grievances/classify", json={
        "text": "इस महीने का पानी का बिल 500 रुपये आया है जो बहुत ज्यादा है, रसीद भी नहीं मिली।",
        "provider": "offline_keyword"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "billing"
    assert data["linked_indicator_code"] == "IND_06"
    assert data["routed_officer_name"] == "R. Karpagam"

def test_submit_grievance_auto_routing():
    # Submit grievance without manual category; verify auto-classification
    payload = {
        "house_id": "KAR-W02-H015",
        "ward_no": 2,
        "citizen_phone": "9840998877",
        "description": "Drinking water smells like rust and muddy dirty water coming from tap"
    }
    res = client.post("/api/v1/grievances", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["ticket_no"].startswith("GRV-")
    assert data["category"] == "quality"
    assert data["linked_indicator_code"] == "IND_05"
    assert data["routed_to_name"] == "S. Selvam"
    assert data["assigned_worker_id"] == 2
