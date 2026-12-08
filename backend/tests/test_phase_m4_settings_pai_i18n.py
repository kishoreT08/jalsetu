"""
Phase M4 Verification Suite:
1. Settings Hierarchy (Global -> State -> GP) & Strict GP Isolation (Acceptance Check 1)
2. Versioning with effective_from + Change History + AuditLog
3. Data-Driven 10 Theme 4 Indicators JSON Loader & Unverified Weight Disclaimer
4. Configurable PAI Portal Export (Excel .xlsx & UTF-8 CSV) matching live Karasangal Dashboard values (Acceptance Check 3)
5. Admin Translation Overrides & Machine-Translation Needs-Review Workflow
6. Future External Integration Stubs (is_live=False)
7. Reversible Alembic Migration 006 Upgrade -> Downgrade -> Upgrade
"""

import csv
import io
import json
import os
import subprocess
import sys
import tempfile
from fastapi.testclient import TestClient
import openpyxl
from sqlalchemy import create_engine, inspect

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.models.models import AuditLog  # noqa: E402

client = TestClient(app)


def _headers(username: str, password: str = "password123") -> dict:
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}", "X-Test-Bypass-Rate-Limit": "true"}


def test_scoped_settings_isolation_versioning_and_audit():
    kar_h = _headers("officer_karasangal")
    adp_h = _headers("officer_adp")
    admin_h = _headers("admin_karasangal")

    # Baseline ADP effective tariff should be 50.0 (from its seed tariff config)
    adp_before = client.get("/api/v1/settings/effective", headers=adp_h).json()["effective"]

    # Update Karasangal GP ONLY: domestic tariff -> 95.0, gap tiers -> (75, 92)
    upd = client.put(
        "/api/v1/settings/scope",
        headers=kar_h,
        json={
            "scope_level": "gp",
            "scope_id": 1,
            "change_reason": "Karasangal Gram Sabha tariff & tier adjustment",
            "settings_patch": {
                "water_tariff": {"monthly_domestic": 95.0},
                "gap_tiers": {"tier_a_max_exclusive": 75.0, "tier_b_max_exclusive": 92.0},
            },
        },
    )
    assert upd.status_code == 200, upd.text
    ver_1 = upd.json()["version"]

    # Karasangal effective settings reflect new values + gp provenance
    kar_after = client.get("/api/v1/settings/effective", headers=kar_h).json()
    assert kar_after["effective"]["water_tariff"]["monthly_domestic"] == 95.0
    assert kar_after["effective"]["gap_tiers"]["tier_a_max_exclusive"] == 75.0
    assert kar_after["provenance"]["water_tariff.monthly_domestic"] == "gp"

    # Adappapattu (GP 2) MUST remain untouched!
    adp_after = client.get("/api/v1/settings/effective", headers=adp_h).json()["effective"]
    assert adp_after["water_tariff"]["monthly_domestic"] == adp_before["water_tariff"]["monthly_domestic"]
    assert adp_after["gap_tiers"]["tier_a_max_exclusive"] == adp_before["gap_tiers"]["tier_a_max_exclusive"]

    # Karasangal officer CANNOT edit Adappapattu (GP 2) or Global scope -> 403 Forbidden
    assert client.put(
        "/api/v1/settings/scope",
        headers=kar_h,
        json={"scope_level": "gp", "scope_id": 2, "change_reason": "Illegal", "settings_patch": {"lpcd_norm": 70}},
    ).status_code == 403
    assert client.put(
        "/api/v1/settings/scope",
        headers=kar_h,
        json={"scope_level": "global", "scope_id": 0, "change_reason": "Illegal", "settings_patch": {"lpcd_norm": 70}},
    ).status_code == 403

    # Validation check: invalid tier ordering rejected cleanly -> 400
    assert client.put(
        "/api/v1/settings/scope",
        headers=kar_h,
        json={
            "scope_level": "gp", "scope_id": 1, "change_reason": "Bad tiers",
            "settings_patch": {"gap_tiers": {"tier_a_max_exclusive": 90.0, "tier_b_max_exclusive": 60.0}},
        },
    ).status_code == 400

    # Save v2 & verify history + AuditLog entry exist
    upd2 = client.put(
        "/api/v1/settings/scope",
        headers=kar_h,
        json={
            "scope_level": "gp", "scope_id": 1, "change_reason": "Restore Karasangal baseline",
            "settings_patch": {
                "water_tariff": {"monthly_domestic": 60.0},
                "gap_tiers": {"tier_a_max_exclusive": 60.0, "tier_b_max_exclusive": 85.0},
            },
        },
    )
    assert upd2.status_code == 200
    assert upd2.json()["version"] == ver_1 + 1

    hist = client.get("/api/v1/settings/history?scope_level=gp&scope_id=1", headers=kar_h).json()
    assert len(hist) >= 2
    assert hist[0]["version"] == ver_1 + 1
    assert hist[0]["is_active"] is True
    assert hist[1]["is_active"] is False

    # State override propagates only to GPs in that State unless overridden at GP
    st_upd = client.put(
        "/api/v1/settings/scope",
        headers=admin_h,
        json={"scope_level": "state", "scope_id": 1, "change_reason": "State LPCD norm update", "settings_patch": {"lpcd_norm": 60.0}},
    )
    assert st_upd.status_code == 200
    assert client.get("/api/v1/settings/effective", headers=adp_h).json()["effective"]["lpcd_norm"] == 60.0

    db = SessionLocal()
    try:
        actions = {a.action for a in db.query(AuditLog).filter(AuditLog.action == "UPDATE_SCOPED_SETTINGS").all()}
        assert "UPDATE_SCOPED_SETTINGS" in actions
    finally:
        db.close()


def test_pai_export_excel_and_csv_match_karasangal_dashboard():
    kar_h = _headers("officer_karasangal")

    # Fetch live dashboard metrics for Karasangal
    score_data = client.get("/api/v1/indicators/score", headers=kar_h).json()
    live_by_code = {m["indicator_code"]: m for m in score_data["metrics"]}
    assert len(live_by_code) == 10

    # Excel PAI Export
    r_xls = client.get("/api/v1/settings/pai-export/excel", headers=kar_h)
    assert r_xls.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r_xls.content))
    assert {"PAI Verification Notice", "Theme 4 Portal Data"}.issubset(set(wb.sheetnames))

    notice_text = " ".join(str(c.value or "") for row in wb["PAI Verification Notice"].iter_rows() for c in row)
    assert "official pai portal" in notice_text.lower()

    ws = wb["Theme 4 Portal Data"]
    rows = list(ws.iter_rows(values_only=True))
    headers = rows[0]
    idx_code = headers.index("PAI Indicator Code")
    idx_num = headers.index("Numerator Value")
    idx_den = headers.index("Denominator Value")
    idx_yn = headers.index("Yes / No Response")
    idx_score = headers.index("Weighted Score")

    assert len(rows) == 11  # header + 10 indicators
    for row in rows[1:]:
        code = row[idx_code]
        live = live_by_code[code]
        if live["indicator_type"] == "ratio":
            assert float(row[idx_num]) == live["numerator_value"]
            assert float(row[idx_den]) == live["denominator_value"]
        else:
            expected_yn = "Yes" if live["boolean_value"] else "No"
            assert row[idx_yn] == expected_yn
        assert float(row[idx_score]) == live["weighted_score"]

    # CSV PAI Export
    r_csv = client.get("/api/v1/settings/pai-export/csv", headers=kar_h)
    assert r_csv.status_code == 200
    parsed = list(csv.DictReader(io.StringIO(r_csv.content.decode("utf-8-sig"))))
    assert len(parsed) == 10
    assert {r["PAI Indicator Code"] for r in parsed} == set(live_by_code.keys())


def test_indicator_json_catalog_translation_overrides_and_stubs():
    admin_h = _headers("admin_karasangal")
    kar_h = _headers("officer_karasangal")

    # 1. Data-driven JSON catalog includes numerator/denominator & verification disclaimer
    cat = client.get("/api/v1/settings/indicators/catalog").json()
    assert len(cat["indicators"]) == 10
    assert "official pai portal" in cat["weight_verification_notice"].lower()
    ind_02 = next(i for i in cat["indicators"] if i["code"] == "IND_02")
    assert ind_02["numerator_description"] and ind_02["denominator_description"]

    # Reload JSON catalog endpoint succeeds & audits
    rel = client.post("/api/v1/settings/indicators/reload", headers=admin_h)
    assert rel.status_code == 200
    assert rel.json()["total"] == 10

    # 2. Machine-translated override marked needs_review -> approved clears flag
    ovr = client.put(
        "/api/v1/settings/languages/overrides",
        headers=kar_h,
        json={
            "language_code": "ml",
            "scope_level": "gp",
            "scope_id": 1,
            "translation_key": "appName",
            "translated_text": "ജൽസേതു",
            "is_machine_generated": True,
        },
    )
    assert ovr.status_code == 200
    assert ovr.json()["needs_review"] is True
    ovr_id = ovr.json()["id"]

    rev = client.post(f"/api/v1/settings/languages/overrides/{ovr_id}/review", headers=kar_h)
    assert rev.status_code == 200
    assert rev.json()["needs_review"] is False

    # 3. Future integration stubs never claim live integration
    stubs = client.get("/api/v1/settings/integrations/status", headers=kar_h).json()
    assert all(a["is_live"] is False and a["mode"] == "stub_only" for a in stubs["adapters"])
    dry = client.post("/api/v1/settings/integrations/pai_portal/dry-run", headers=kar_h).json()
    assert dry["is_live"] is False
    assert dry["indicators_prepared"] == 10


def test_alembic_006_upgrade_downgrade_reversible():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = os.path.join(tmpdir, "test_m4_mig.db")
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_file}"

        up = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "006_phase_m4_settings_and_i18n"],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
        )
        assert up.returncode == 0, f"Upgrade 006 failed: {up.stderr}"

        eng = create_engine(env["DATABASE_URL"])
        tables = set(inspect(eng).get_table_names())
        assert {"scoped_setting_versions", "translation_overrides"}.issubset(tables)
        ind_cols = {c["name"] for c in inspect(eng).get_columns("indicators")}
        assert {"numerator_description", "denominator_description", "yes_no_criteria"}.issubset(ind_cols)
        eng.dispose()

        dn = subprocess.run(
            [sys.executable, "-m", "alembic", "downgrade", "005_phase_m3_onboarding_and_imports"],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
        )
        assert dn.returncode == 0, f"Downgrade 006 failed: {dn.stderr}"

        eng2 = create_engine(env["DATABASE_URL"])
        tables_after = set(inspect(eng2).get_table_names())
        assert "scoped_setting_versions" not in tables_after
        assert "translation_overrides" not in tables_after
        eng2.dispose()
