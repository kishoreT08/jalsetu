import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def get_auth_token(username="officer_karasangal", password="password123"):
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]

def test_get_all_water_assets():
    """Verify map assets endpoint returns ponds, tanks, wells and feeder channels."""
    res = client.get("/api/v1/water-assets/all")
    assert res.status_code == 200
    assets = res.json()
    assert len(assets) > 0

    categories = {a["category"] for a in assets}
    assert "source" in categories
    assert "water_body" in categories
    assert "feeder_channel" in categories

    # Verify feeder channel structure
    fc = next((a for a in assets if a["category"] == "feeder_channel"), None)
    assert fc is not None
    assert "coordinates" in fc
    assert "length_meters" in fc
    assert "silt_depth_cm" in fc


def test_get_feeder_channels():
    """Verify feeder channels list returns Varathu Vaikkal supply lines."""
    res = client.get("/api/v1/water-assets/channels")
    assert res.status_code == 200
    channels = res.json()
    assert len(channels) >= 3

    periya_eri_fc = next((c for c in channels if c["channel_code"] == "FC-KAR-01"), None)
    assert periya_eri_fc is not None
    assert periya_eri_fc["is_mgnregs_eligible"] is True
    assert periya_eri_fc["length_meters"] > 1000


def test_resident_report_blockage_and_duplicate_merging():
    """
    Test 1-tap resident blockage report with photo and pin.
    Verify that a second report near the same location (<50m) merges automatically.
    """
    # 1. Resident reports blockage at North Culvert (12.9350, 80.0550)
    payload1 = {
        "asset_type": "feeder_channel",
        "location_name": "Test Inlet Culvert Feeder Channel",
        "latitude": 12.935000,
        "longitude": 80.055000,
        "blockage_type": "solid_waste",
        "severity": "high",
        "description": "Plastic sacks and tree logs choking the culvert mouth.",
        "photo_url": "/evidence/test_blockage_photo_1.jpg",
        "photo_size_kb": 750,
        "citizen_name": "K. Murugan",
        "citizen_phone": "9840112233"
    }

    res1 = client.post("/api/v1/water-assets/blockages", json=payload1)
    assert res1.status_code == 201
    report1 = res1.json()
    assert report1["ticket_no"].startswith("BLK-")
    assert report1["status"] == "reported"
    assert report1["is_cleared"] is False
    assert report1["duplicate_count"] >= 1
    assert report1["is_mgnregs_nrm_eligible"] is True
    primary_id = report1["id"]

    # 2. Second resident reports another blockage 15 meters away (12.935100, 80.055050)
    payload2 = {
        "asset_type": "feeder_channel",
        "location_name": "Test Inlet Culvert Near Road",
        "latitude": 12.935100,
        "longitude": 80.055050,
        "blockage_type": "solid_waste",
        "severity": "high",
        "description": "Also noticed water backing up into road ditch due to same culvert choke.",
        "photo_url": "/evidence/test_blockage_photo_2.jpg",
        "photo_size_kb": 680,
        "citizen_name": "S. Lakshmi",
        "citizen_phone": "9840223344"
    }

    res2 = client.post("/api/v1/water-assets/blockages", json=payload2)
    assert res2.status_code == 200 # Merged into existing
    report2 = res2.json()
    assert report2["id"] == primary_id
    assert report2["duplicate_count"] >= 2 # Successfully incremented!


def test_officer_clearance_with_before_after_proof():
    """
    Test Officer reviews blockage, requires mandatory after-clearing proof,
    and updates status to cleared.
    """
    token = get_auth_token("officer_karasangal", "password123")
    headers = {"Authorization": f"Bearer {token}"}

    # Create a fresh blockage report
    create_res = client.post("/api/v1/water-assets/blockages", json={
        "asset_type": "pond",
        "location_name": "Test Temple Tank Sluice Gate",
        "latitude": 12.915000,
        "longitude": 80.046500,
        "blockage_type": "invasive_weeds",
        "severity": "medium",
        "description": "Water hyacinth dense growth at intake sluice.",
        "photo_url": "/evidence/test_weeds_before.jpg",
        "photo_size_kb": 540,
        "citizen_name": "P. Annamalai"
    })
    assert create_res.status_code == 201
    blk_id = create_res.json()["id"]

    # Attempt clearance without after photo proof (must fail 400)
    fail_res = client.post(f"/api/v1/water-assets/blockages/{blk_id}/clear", json={
        "after_photo_url": "",
        "clearing_notes": "Weed clearing completed."
    }, headers=headers)
    assert fail_res.status_code == 400

    # Clearance with mandatory after photo proof and notes
    clear_res = client.post(f"/api/v1/water-assets/blockages/{blk_id}/clear", json={
        "after_photo_url": "/evidence/test_weeds_cleared_after.jpg",
        "clearing_notes": "Panchayat maintenance squad de-weeded the sluice. Water flow restored.",
        "mgnregs_person_days_used": 45
    }, headers=headers)
    assert clear_res.status_code == 200
    cleared = clear_res.json()
    assert cleared["is_cleared"] is True
    assert cleared["status"] == "cleared"
    assert cleared["after_photo_url"] == "/evidence/test_weeds_cleared_after.jpg"
    assert cleared["cleared_by_name"] is not None


def test_desilting_priorities_and_mgnregs_nrm_tagging():
    """Verify automated desilting priority ranking and MGNREGS candidate tagging."""
    res = client.get("/api/v1/water-assets/desilting-priorities")
    assert res.status_code == 200
    priorities = res.json()
    assert len(priorities) > 0

    # Verify ranks are ordered 1, 2, 3...
    ranks = [p["rank"] for p in priorities]
    assert ranks == list(range(1, len(ranks) + 1))

    # Verify MGNREGS NRM candidate tags
    for p in priorities:
        assert "priority_score" in p
        assert p["is_mgnregs_nrm_candidate"] is True
        assert p["mgnregs_estimated_person_days"] > 0
        assert p["estimated_budget_inr"] > 0
        assert "action_required" in p


def test_sentinel2_ndwi_layer():
    """Verify free Sentinel-2 NDWI imagery water spread calculation and features."""
    res = client.get("/api/v1/water-assets/satellite-ndwi")
    assert res.status_code == 200
    data = res.json()

    assert data["panchayat_name"] == "Karasangal Gram Panchayat"
    assert "Sentinel-2" in data["satellite_mission"]
    assert "NDWI" in data["ndwi_formula"]
    assert data["total_water_spread_hectares"] > 0
    assert data["saturation_percentage"] > 0
    assert len(data["features"]) >= 4

    # Verify individual feature properties
    periya_eri = next((f for f in data["features"] if "Periya Eri" in f["name"]), None)
    assert periya_eri is not None
    assert periya_eri["ndwi_mean"] > 0.15 # Open water
    assert len(periya_eri["coordinates"]) >= 4
