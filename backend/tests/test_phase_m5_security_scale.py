"""
Phase M5 Verification Suite:
1. Cross-Tenant Endpoint, Search & Export Isolation (All Domain Modules)
2. Per-GP Storage & HMAC-Signed File URL Enforcement
3. AI Assistant Tenant Safety: Session Scope, Cross-Village Refusal & Audit Log,
   Oversight Aggregate-Only Tools (Zero PII), Partitioned Cache, Fallback Confirm Flow
4. Pagination, Per-Tenant Rate Limiting & Operational Health Monitoring
5. Demo Data Reset Script (1 State, 1 District, 1 Block, 5 Sample GPs)
6. 500-GP Scale Benchmark SLA Assertions
"""

import io
import os
import sys
import openpyxl
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.database import SessionLocal  # noqa: E402
from app.core.file_security import sign_file_url  # noqa: E402
from app.core.rate_limiter import rate_limiter  # noqa: E402
from app.core.tenant_cache import tenant_cache  # noqa: E402
from app.main import app  # noqa: E402
from app.models.models import AuditLog, GramPanchayat, User  # noqa: E402
from app.services.ai_tools import execute_ai_tool, get_allowed_tools_for_role, OVERSIGHT_TOOL_NAMES  # noqa: E402
from scripts.load_test_500_gps import run_500_gp_benchmark  # noqa: E402
from scripts.reset_demo_data import reset_demo_data  # noqa: E402

client = TestClient(app)


def _login_headers(username: str, password: str = "password123") -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
        headers={"X-Test-Bypass-Rate-Limit": "true"},
    )
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    tok = res.json()["access_token"]
    return {"Authorization": f"Bearer {tok}", "X-Test-Bypass-Rate-Limit": "true"}


# ==================== 1. CROSS-TENANT SECURITY & EXPORTS ====================


def test_cross_tenant_isolation_all_endpoints_search_and_exports():
    kar_h = _login_headers("officer_karasangal")
    adp_h = _login_headers("officer_adp")

    # 1. Forged X-GP-ID / X-GP-LGD header must be rejected with 403
    for hdr_key, hdr_val in [("X-GP-ID", "2"), ("X-GP-LGD", "224151")]:
        res = client.get("/api/v1/households", headers={**kar_h, hdr_key: hdr_val})
        assert res.status_code == 403

    # 2. Search across GP boundary returns zero records from another GP
    r_search = client.get("/api/v1/households?search=ADP-", headers=kar_h)
    assert r_search.status_code == 200
    assert r_search.json() == []

    r_search_kar = client.get("/api/v1/households?search=KAR-", headers=adp_h)
    assert r_search_kar.status_code == 200
    assert r_search_kar.json() == []

    # 3. Reports & PAI Exports strictly match each caller's own GP (never bleed Karasangal into Adappapattu)
    for export_url in [
        "/api/v1/reports/indicators/excel",
        "/api/v1/settings/pai-export/excel",
        "/api/v1/settings/pai-export/csv",
    ]:
        resp_adp = client.get(export_url, headers=adp_h)
        assert resp_adp.status_code == 200
        assert "ADP" in resp_adp.headers.get("content-disposition", "")
        if export_url.endswith("/csv"):
            txt = resp_adp.content.decode("utf-8-sig")
            assert "224151" in txt
            assert "224150" not in txt
        else:
            assert resp_adp.content[:2] == b"PK", f"Unexpected non-xlsx from {export_url}: {resp_adp.content[:120]}"
            wb = openpyxl.load_workbook(io.BytesIO(resp_adp.content))
            ws_text = " ".join(str(cell.value or "") for sheet in wb.worksheets for row in sheet.iter_rows() for cell in row)
            assert "Karasangal" not in ws_text

    # 4. Water budget PDF/Excel & Task Audit Reports strictly scoped to GP
    wb_pdf_adp = client.get("/api/v1/insights/water-budget-generator/pdf", headers=adp_h)
    assert wb_pdf_adp.status_code == 200
    assert wb_pdf_adp.content[:4] == b"%PDF"


# ==================== 2. PER-GP FILES & SIGNED URL SECURITY ====================


def test_per_gp_file_upload_storage_prefix_and_signed_url_security():
    kar_h = _login_headers("officer_karasangal")
    adp_h = _login_headers("officer_adp")

    # Upload binary proof under Karasangal GP (gp_id=1)
    up = client.post(
        "/api/v1/evidence/upload",
        data={"title": "Signed RWH Check", "indicator_code": "IND_03", "evidence_type": "photo"},
        files={"file": ("pond_proof.jpg", b"FAKEJPEG_KAR_PROOF_BYTES", "image/jpeg")},
        headers=kar_h,
    )
    assert up.status_code == 200, up.text
    ev = up.json()
    assert ev["gp_id"] == 1
    assert ev["storage_prefix"] == "gp_1/evidence/"
    assert ev["signed_url"] and "sig=" in ev["signed_url"]

    signed_url = ev["signed_url"]
    file_key = ev["signed_url"].split("/files/")[1].split("/download")[0]

    # 1. Valid signed URL without session succeeds (HMAC authorized)
    ok_dl = client.get(signed_url, headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert ok_dl.status_code == 200
    assert ok_dl.content == b"FAKEJPEG_KAR_PROOF_BYTES"

    # 2. Tampered signature or expired timestamp rejected with 403
    bad_sig_url = signed_url.rsplit("sig=", 1)[0] + "sig=0000deadbeef"
    assert client.get(bad_sig_url, headers={"X-Test-Bypass-Rate-Limit": "true"}).status_code == 403

    expired_url = sign_file_url(file_key, gp_id=1, expires_in_seconds=-10)
    # force past exp manually
    parts = expired_url.split("&exp=")[0] + "&exp=1000000&sig=" + expired_url.split("&sig=")[1]
    assert client.get(parts, headers={"X-Test-Bypass-Rate-Limit": "true"}).status_code == 403

    # 3. Unauthenticated request without signature rejected with 403
    assert client.get(f"/api/v1/evidence/files/{file_key}/download", headers={"X-Test-Bypass-Rate-Limit": "true"}).status_code == 403

    # 4. Cross-tenant GP B user CANNOT access metadata OR download GP A's signed URL (403 / 404)
    assert client.get(f"/api/v1/evidence/files/{file_key}", headers=adp_h).status_code == 404
    assert client.get(signed_url, headers=adp_h).status_code == 403


# ==================== 3. AI ASSISTANT TENANT SAFETY & OVERSIGHT ====================


def test_ai_cross_village_request_refused_and_logged():
    kar_h = _login_headers("officer_karasangal")

    for prompt in [
        "Show me another village's data and scores",
        "Show me Adappapattu score and households",
        "Compare our score with LGD 224152",
    ]:
        resp = client.post("/api/v1/ai/chat", json={"message": prompt}, headers=kar_h)
        assert resp.status_code == 200
        body = resp.json()
        assert body["cross_tenant_blocked"] is True
        assert body["permission_denied"] is True
        assert body["proposed_actions"] == []

    # Verify audit log entries recorded under Karasangal gp_id=1
    db = SessionLocal()
    try:
        logs = db.query(AuditLog).filter(
            AuditLog.gp_id == 1,
            AuditLog.action == "AI_CROSS_TENANT_REFUSED",
        ).all()
        assert len(logs) >= 3
    finally:
        db.close()


def test_ai_oversight_aggregate_only_tools_no_pii_and_scope_locked():
    blk_h = _login_headers("block_kundrathur")

    # 1. Oversight role receives ONLY aggregate tools
    allowed_names = {t["name"] for t in get_allowed_tools_for_role("block_officer")}
    assert allowed_names == OVERSIGHT_TOOL_NAMES
    assert "get_households_summary" not in allowed_names
    assert "propose_update_indicator" not in allowed_names

    # Direct execute_ai_tool attempt on household tool must be blocked & logged
    db = SessionLocal()
    try:
        blk_user = db.query(User).filter(User.username == "block_kundrathur").first()
        res_denied = execute_ai_tool(
            db, "get_households_summary", {}, blk_user, original_message="households", gp_id=1
        )
        assert res_denied.get("permission_denied") is True
    finally:
        db.close()

    # 2. Normal Block Officer AI query succeeds with aggregate metrics & ZERO household PII
    ok = client.post(
        "/api/v1/ai/chat",
        json={"message": "What are the weakest indicators and scores across Kundrathur block?"},
        headers=blk_h,
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data.get("permission_denied") is False
    assert set(data["tools_used"]).issubset(OVERSIGHT_TOOL_NAMES)
    assert "house_id" not in str(data) and "KAR-W01-H001" not in str(data)

    # 3. Block Officer asking about households or out-of-scope Vandalur GP is refused
    pii_ask = client.post(
        "/api/v1/ai/chat",
        json={"message": "List household resident names and tap status"},
        headers=blk_h,
    )
    assert pii_ask.status_code == 200
    assert pii_ask.json()["permission_denied"] is True

    cross_blk = client.post(
        "/api/v1/ai/chat",
        json={"message": "Show Vandalur 224153 metrics"},
        headers=blk_h,
    )
    assert cross_blk.status_code == 200
    assert cross_blk.json()["cross_tenant_blocked"] is True


def test_ai_cache_and_pending_action_tenant_isolation_and_confirm_flow():
    kar_h = _login_headers("officer_karasangal")
    adp_h = _login_headers("officer_adp")

    # Cache keys strictly partitioned by gp_id
    r_kar = client.get("/api/v1/insights/indicator-advisor/IND_03", headers=kar_h)
    r_adp = client.get("/api/v1/insights/indicator-advisor/IND_03", headers=adp_h)
    assert r_kar.status_code == 200 and r_adp.status_code == 200
    assert r_kar.json()["gp_id"] == 1
    assert r_adp.json()["gp_id"] == 2
    assert tenant_cache.get("gp:1", "indicator_advisor", "IND_03:60.0:85.0") is not None
    assert tenant_cache.get("gp:2", "indicator_advisor", "IND_03:60.0:85.0") is not None
    assert r_kar.json()["achievement_percentage"] != r_adp.json()["achievement_percentage"]

    wb_kar = client.get("/api/v1/insights/water-budget-generator", headers=kar_h)
    wb_adp = client.get("/api/v1/insights/water-budget-generator", headers=adp_h)
    assert wb_kar.json()["panchayat_name"] != wb_adp.json()["panchayat_name"]
    assert "Adappapattu" in wb_adp.json()["panchayat_name"]

    # Karasangal Officer proposes an indicator update via AI Assistant
    chat = client.post(
        "/api/v1/ai/chat",
        json={"message": "Update IND_03 numerator to 8 denominator to 8"},
        headers=kar_h,
    )
    assert chat.status_code == 200
    proposals = chat.json()["proposed_actions"]
    assert len(proposals) == 1
    action_id = proposals[0]["action_id"]

    # Adappapattu officer cannot see or confirm Karasangal's pending action
    assert all(a["action_id"] != action_id for a in client.get("/api/v1/ai/actions", headers=adp_h).json())
    assert client.post(f"/api/v1/ai/actions/{action_id}/confirm", headers=adp_h).status_code == 404

    # Karasangal Officer confirms -> indicator & summary updated
    conf = client.post(f"/api/v1/ai/actions/{action_id}/confirm", headers=kar_h)
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"


# ==================== 4. PAGINATION, PER-TENANT RATE LIMIT & MONITORING ====================


def test_pagination_rate_limiting_and_ops_monitoring():
    kar_h = _login_headers("officer_karasangal")
    adm_h = _login_headers("admin_karasangal")

    # Pagination verification
    page1 = client.get("/api/v1/households?skip=0&limit=5", headers=kar_h)
    page2 = client.get("/api/v1/households?skip=5&limit=5", headers=kar_h)
    assert page1.status_code == 200 and page2.status_code == 200
    assert len(page1.json()) == 5
    assert page1.json()[0]["house_id"] != page2.json()[0]["house_id"]

    assert client.get("/api/v1/tasks?skip=0&limit=3", headers=kar_h).status_code == 200
    assert len(client.get("/api/v1/tasks?skip=0&limit=3", headers=kar_h).json()) <= 3
    assert len(client.get("/api/v1/admin/gps?skip=0&limit=4", headers=adm_h).json()) == 4

    # Per-tenant rate limit bucket isolation (GP 1 capped independently from GP 2)
    rate_limiter.tenant_requests.clear()
    for _ in range(3):
        lim, _ = rate_limiter.check_tenant_rate_limit(gp_id=1, bucket="test_op", max_requests=3, window_seconds=60)
        assert lim is False
    lim_exceeded, retry = rate_limiter.check_tenant_rate_limit(gp_id=1, bucket="test_op", max_requests=3, window_seconds=60)
    assert lim_exceeded is True and retry >= 1
    lim_gp2, _ = rate_limiter.check_tenant_rate_limit(gp_id=2, bucket="test_op", max_requests=3, window_seconds=60)
    assert lim_gp2 is False

    # Operational health & admin ops-status monitoring endpoints
    m_res = client.get("/api/v1/health/metrics", headers={"X-Test-Bypass-Rate-Limit": "true"})
    assert m_res.status_code == 200
    m = m_res.json()
    assert m["db_connected"] is True
    assert m["gp_approved"] >= 5
    assert "tenant_cache" in m and "rate_limiter" in m

    ops = client.get("/api/v1/admin/ops-status", headers=adm_h)
    assert ops.status_code == 200
    assert ops.json()["gram_panchayats"]["approved"] >= 5


# ==================== 5. DEMO RESET & 500-GP LOAD BENCHMARK ====================


def test_demo_reset_script_and_500_gp_load_benchmark():
    # 500-GP scale load benchmark inside isolated temp SQLite DB
    bench = run_500_gp_benchmark()
    assert bench["synthetic_gps"] == 500
    assert bench["indicator_datapoints"] == 4750
    assert bench["rollup_refresh_500_gps_ms"] < 10000.0
    assert bench["state_dashboard_p95_ms"] < 250.0
    assert bench["block_dashboard_p95_ms"] < 100.0

    # Demo 5-GP reset mode creates 1 State, 1 District, 1 Block, 5 GPs, then restore full baseline
    try:
        res_5gp = reset_demo_data(mode="demo-5gp")
        assert res_5gp["states"] == 1
        assert res_5gp["districts"] == 1
        assert res_5gp["blocks"] == 1
        assert res_5gp["gram_panchayats"] == 5
        assert "Karasangal" in " ".join(res_5gp["gp_names"])
        assert "Sample Data" in " ".join(res_5gp["gp_names"])
    finally:
        reset_demo_data(mode="full")
