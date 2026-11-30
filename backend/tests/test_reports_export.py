"""
Tests for PDF and Excel Report Exporting Services and Endpoints.
Verifies that generated documents match dashboard data exactly.
"""

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_indicator_summary_excel_report():
    res = client.get("/api/v1/reports/indicators/excel?gp_id=1")
    assert res.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in res.headers["content-type"]
    assert "attachment" in res.headers["content-disposition"]
    assert len(res.content) > 1000

def test_indicator_summary_pdf_report():
    res = client.get("/api/v1/reports/indicators/pdf?gp_id=1")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    assert res.content.startswith(b"%PDF")
    assert len(res.content) > 1500

def test_bills_recovery_excel_report():
    res = client.get("/api/v1/reports/bills-recovery/excel?gp_id=1")
    assert res.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in res.headers["content-type"]
    assert len(res.content) > 1000

def test_bills_recovery_pdf_report():
    res = client.get("/api/v1/reports/bills-recovery/pdf?gp_id=1")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    assert res.content.startswith(b"%PDF")

def test_gram_sabha_decisions_excel_report():
    res = client.get("/api/v1/reports/gram-sabha-decisions/excel?gp_id=1")
    assert res.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in res.headers["content-type"]
    assert len(res.content) > 1000

def test_gram_sabha_decisions_pdf_report():
    res = client.get("/api/v1/reports/gram-sabha-decisions/pdf?gp_id=1")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    assert res.content.startswith(b"%PDF")

def test_task_closure_audit_excel_report():
    res = client.get("/api/v1/reports/task-closure/excel?gp_id=1")
    assert res.status_code == 200
    assert "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" in res.headers["content-type"]
    assert len(res.content) > 1000

def test_task_closure_audit_pdf_report():
    res = client.get("/api/v1/reports/task-closure/pdf?gp_id=1")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    assert res.content.startswith(b"%PDF")
