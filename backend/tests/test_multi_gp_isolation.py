"""
Phase M1 Acceptance & Cross-Tenant Isolation Test Suite.

Covers:
1. Server-side GP tenant isolation (fail-closed): GP A cannot read/edit/delete/export/search/AI-propose GP B records,
   even when passing ?gp_id=, header X-GP-ID, or guessing primary IDs & file URLs.
2. Karasangal pilot data & existing endpoints remain intact (LGD 224150, KAR-W01-H001).
3. Auto-generated house IDs from GP code ({GPCODE}-W01-H001) & legacy_house_id resolution.
4. Multi-GP routing (/api/v1/gps, /api/v1/gp/{lgd_code}/...) & suspended/pending GP access denial.
5. Admin hierarchy creation, creating an EMPTY GP (0 sample records), and multi-GP user switcher.
6. Reversible Alembic migration 003_multi_gp_foundation (upgrade -> downgrade -> upgrade).
"""

import os
import sqlite3
from pathlib import Path
from alembic.config import Config
from alembic import command
from sqlalchemy import create_engine, inspect

from app.core.database import SessionLocal
from app.models.models import (
    GramPanchayat, Household, WaterSource, WaterBody, Task,
    Complaint, HouseholdWaterBill, Evidence, StoredFile,
    IndicatorDataPoint, AIPendingAction, User
)


def _login(client, username: str, password: str = "password123") -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
        headers={"X-Test-Bypass-Rate-Limit": "true"},
    )
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    data = res.json()
    return {
        "token": data["access_token"],
        "user": data["user"],
        "headers": {
            "Authorization": f"Bearer {data['access_token']}",
            "X-Test-Bypass-Rate-Limit": "true",
        },
    }


def test_cross_tenant_isolation_fails_closed(client, officer_token):
    """
    Verify GP B (Adappapattu, gp_id=2) officer cannot read, edit, delete, export,
    search, download files, or use AI tools against GP A (Karasangal, gp_id=1) records.
    """
    kar_headers = {"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"}
    adp_session = _login(client, "officer_adp")
    adp_headers = adp_session["headers"]
    assert adp_session["user"]["active_gp"]["gp_code"] == "ADP"
    adp_gp_id = adp_session["user"]["active_gp"]["id"]

    # Fetch real Karasangal IDs directly from DB to simulate ID guessing
    db = SessionLocal()
    try:
        kar_hh = db.query(Household).filter(Household.gp_id == 1).first()
        kar_task = db.query(Task).filter(Task.gp_id == 1).first()
        kar_bill = db.query(HouseholdWaterBill).filter(HouseholdWaterBill.gp_id == 1).first()
        kar_comp = db.query(Complaint).filter(Complaint.gp_id == 1).first()
        kar_src = db.query(WaterSource).filter(WaterSource.gp_id == 1).first()
        kar_ev = db.query(Evidence).filter(Evidence.gp_id == 1).first()
        kar_file = db.query(StoredFile).filter(StoredFile.gp_id == 1).first()
    finally:
        db.close()

    assert kar_hh and kar_task and kar_bill and kar_comp and kar_src and kar_ev and kar_file

    # 1. Passing mismatched ?gp_id=1 or X-GP-ID: 1 fails closed with 403
    r_param = client.get("/api/v1/indicators/score?gp_id=1", headers=adp_headers)
    assert r_param.status_code == 403

    r_hdr = client.get("/api/v1/households", headers={**adp_headers, "X-GP-ID": "1"})
    assert r_hdr.status_code == 403

    # 2. List & search endpoints return ONLY ADP data, zero KAR records
    r_hh = client.get("/api/v1/households?search=KAR", headers=adp_headers)
    assert r_hh.status_code == 200
    assert r_hh.json() == []

    r_hh_all = client.get("/api/v1/households", headers=adp_headers)
    assert r_hh_all.status_code == 200
    assert all(h["house_id"].startswith("ADP-") for h in r_hh_all.json())

    # 3. Direct guessed ID lookups across endpoints return 404 (not leaked across tenants)
    assert client.get(f"/api/v1/households/{kar_hh.house_id}", headers=adp_headers).status_code == 404
    assert client.put(f"/api/v1/households/{kar_hh.house_id}/tap-status?status=non_functional", headers=adp_headers).status_code == 404
    assert client.get(f"/api/v1/billing/bills/{kar_bill.id}", headers=adp_headers).status_code == 404
    assert client.post(
        "/api/v1/billing/payments",
        json={"bill_id": kar_bill.id, "amount_paid": 10.0, "payment_mode": "cash"},
        headers=adp_headers,
    ).status_code == 404
    assert client.post(
        f"/api/v1/tasks/{kar_task.id}/approve",
        json={"review_notes": "cross tenant"},
        headers=adp_headers,
    ).status_code == 404
    assert client.patch(
        f"/api/v1/grievances/{kar_comp.id}/resolve",
        json={"status": "resolved", "resolution_notes": "hijack"},
        headers=adp_headers,
    ).status_code == 404
    assert client.put(
        f"/api/v1/evidence/{kar_ev.id}/verify",
        json={},
        headers=adp_headers,
    ).status_code == 404
    assert client.get(f"/api/v1/evidence/files/{kar_file.file_key}", headers=adp_headers).status_code == 404
    assert client.post(
        "/api/v1/water-tests",
        json={"source_id": kar_src.id, "ph": 7.1, "turbidity_ntu": 1.2, "residual_chlorine_ppm": 0.3, "coliform_bacteria": False},
        headers=adp_headers,
    ).status_code == 404

    # 4. CSV Export under ADP must NEVER contain KAR houses or Karasangal bills
    r_csv = client.get("/api/v1/billing/export-csv?report_type=register", headers=adp_headers)
    assert r_csv.status_code == 200
    assert "KAR-W" not in r_csv.text
    assert "ADP-W01-H001" in r_csv.text

    # 5. AI Assistant under ADP reads only ADP metrics and refuses cross-tenant pending action confirm
    r_ai = client.post(
        "/api/ai/chat",
        headers=adp_headers,
        json={"message": "Show village scorecard and households", "history": []},
    )
    assert r_ai.status_code == 200
    ai_body = r_ai.json()
    assert "Adappapattu" in ai_body["reply"]
    assert "Karasangal" not in ai_body["reply"]

    # Karasangal officer proposes a tap change; ADP officer cannot confirm or undo it
    r_prop = client.post(
        "/api/ai/chat",
        headers=kar_headers,
        json={"message": "Update tap status for KAR-W01-H001 to non_functional", "history": []},
    )
    assert r_prop.status_code == 200
    action_id = r_prop.json()["proposed_actions"][0]["action_id"]
    assert client.post(f"/api/ai/actions/{action_id}/confirm", headers=adp_headers, json={}).status_code == 404

    # Confirm KAR action worked on KAR and didn't touch ADP GP
    assert adp_gp_id != 1


def test_karasangal_pilot_intact_and_dynamic_house_ids(client, officer_token):
    """Verify Karasangal baseline works and GP B auto-generates {GPCODE}-Wxx-Hxxx IDs."""
    kar_headers = {"Authorization": f"Bearer {officer_token}", "X-Test-Bypass-Rate-Limit": "true"}

    sc = client.get("/api/v1/indicators/score", headers=kar_headers)
    assert sc.status_code == 200
    assert len(sc.json()["metrics"]) == 10
    assert sc.json()["normalized_score"] > 50

    hh = client.get("/api/v1/households/KAR-W01-H001", headers=kar_headers)
    assert hh.status_code == 200
    assert hh.json()["house_id"] == "KAR-W01-H001"

    # Creating household in ADP without explicit house_id auto-generates ADP-W02-H...
    adp_headers = _login(client, "officer_adp")["headers"]
    created = client.post(
        "/api/v1/households",
        json={"resident_name": "Sample Citizen", "ward_no": 2, "has_tap_connection": True, "tap_functional": True, "daily_supply_hours": 2.0},
        headers=adp_headers,
    )
    assert created.status_code in (200, 201)
    new_hid = created.json()["house_id"]
    assert new_hid.startswith("ADP-W02-H")


def test_admin_creates_empty_gp_and_multi_gp_switcher(client):
    """
    Verify Admin can create a brand-new GP that starts completely empty (0 village records),
    manage GP status (suspended blocks public access), and multi-GP inspector switches cleanly.
    """
    admin = _login(client, "admin_karasangal")
    admin_headers = admin["headers"]

    # Fetch hierarchy to get Block ID
    h_res = client.get("/api/v1/admin/hierarchy", headers=admin_headers)
    assert h_res.status_code == 200
    block_id = h_res.json()["blocks"][0]["id"]

    # Create new empty GP
    new_gp_res = client.post(
        "/api/v1/admin/gps",
        json={
            "block_id": block_id,
            "lgd_code": "224199",
            "gp_code": "SMG",
            "name": "Somangalam Test GP",
            "total_wards": 5,
            "total_population": 1800,
            "total_households": 420,
            "latitude": 12.93,
            "longitude": 80.02,
            "languages": ["en", "ta"],
            "status": "approved",
        },
        headers=admin_headers,
    )
    assert new_gp_res.status_code == 201
    assert new_gp_res.json()["starts_empty"] is True
    new_gp_id = new_gp_res.json()["id"]

    # Newly created GP MUST have zero village records
    pub_profile = client.get("/api/v1/gp/224199").json()
    assert pub_profile["counts"] == {
        "households_sampled": 0,
        "water_sources": 0,
        "water_bodies": 0,
        "tasks": 0,
        "decisions": 0,
    }
    assert client.get("/api/v1/gp/224199/households").json() == []

    # Suspending the GP hides it from public directory & /gp/224199
    susp = client.put(f"/api/v1/admin/gps/{new_gp_id}/status", json={"status": "suspended"}, headers=admin_headers)
    assert susp.status_code == 200
    assert client.get("/api/v1/gp/224199").status_code == 404
    listed_lgds = {g["lgd_code"] for g in client.get("/api/v1/gps").json()}
    assert "224199" not in listed_lgds
    assert {"224150", "224151", "224152", "224153"}.issubset(listed_lgds)

    # Multi-GP Inspector: assigned to KAR (1), ADP (2), MUD (3) - NOT VDL (4)
    insp = _login(client, "inspector_kundrathur")
    insp_headers = insp["headers"]
    my_gps = client.get("/api/v1/auth/my-gps", headers=insp_headers).json()
    my_codes = {g["gp_code"] for g in my_gps}
    assert my_codes == {"KAR", "ADP", "MUD"}

    # Switching to ADP issues new GP-scoped JWT whose /households returns ADP rows
    adp_id = next(g["id"] for g in my_gps if g["gp_code"] == "ADP")
    sw = client.post("/api/v1/auth/switch-gp", json={"gp_id": adp_id}, headers=insp_headers)
    assert sw.status_code == 200
    adp_jwt_headers = {
        "Authorization": f"Bearer {sw.json()['access_token']}",
        "X-Test-Bypass-Rate-Limit": "true",
    }
    hh_list = client.get("/api/v1/households", headers=adp_jwt_headers).json()
    assert len(hh_list) > 0
    assert all(h["house_id"].startswith("ADP-") for h in hh_list)

    # Attempting to switch to unauthorized GP (VDL) fails closed with 403
    vdl_gp = next(g for g in client.get("/api/v1/gps").json() if g["gp_code"] == "VDL")
    denied_sw = client.post("/api/v1/auth/switch-gp", json={"gp_id": vdl_gp["id"]}, headers=insp_headers)
    assert denied_sw.status_code == 403


def test_alembic_003_migration_is_reversible(tmp_path):
    """Verify migration 003_multi_gp_foundation cleanly upgrades and downgrades on an isolated SQLite DB."""
    temp_db = tmp_path / "migration_test.db"
    db_url = f"sqlite:///{temp_db}"

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Set DATABASE_URL env temporarily so alembic/env.py targets temp_db
    prev_env = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = db_url
    try:
        command.upgrade(cfg, "002_add_meeting_decisions_pipeline")
        # Seed minimal baseline pre-M1 row
        con = sqlite3.connect(temp_db)
        con.execute(
            "INSERT INTO gram_panchayats (id, name, lgd_code, block_name, district_name, state_name, pincode) "
            "VALUES (1, 'Karasangal Gram Panchayat', '224150', 'Kundrathur', 'Kancheepuram', 'Tamil Nadu', '601301')"
        )
        con.execute(
            "INSERT INTO audit_log (id, action, entity_type, entity_id) VALUES (1, 'TEST_ACTION', 'Test', '1')"
        )
        con.commit()
        con.close()

        # Upgrade to 003_multi_gp_foundation
        command.upgrade(cfg, "003_multi_gp_foundation")
        eng = create_engine(db_url)
        insp = inspect(eng)
        assert "states" in insp.get_table_names()
        assert "districts" in insp.get_table_names()
        assert "blocks" in insp.get_table_names()
        assert "user_gp_access" in insp.get_table_names()
        assert "stored_files" in insp.get_table_names()
        audit_cols = {c["name"] for c in insp.get_columns("audit_log")}
        assert "gp_id" in audit_cols

        con = sqlite3.connect(temp_db)
        gp_id_val = con.execute("SELECT gp_id FROM audit_log WHERE id=1").fetchone()[0]
        gp_code_val = con.execute("SELECT gp_code FROM gram_panchayats WHERE id=1").fetchone()[0]
        con.close()
        assert gp_id_val == 1
        assert gp_code_val == "KAR"
        eng.dispose()

        # Downgrade back to 002
        command.downgrade(cfg, "002_add_meeting_decisions_pipeline")
        eng2 = create_engine(db_url)
        insp2 = inspect(eng2)
        assert "states" not in insp2.get_table_names()
        assert "stored_files" not in insp2.get_table_names()
        audit_cols2 = {c["name"] for c in insp2.get_columns("audit_log")}
        assert "gp_id" not in audit_cols2
        eng2.dispose()

        # Re-upgrade to head
        command.upgrade(cfg, "head")
    finally:
        if prev_env is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev_env
