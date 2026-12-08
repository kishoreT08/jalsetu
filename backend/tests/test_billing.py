"""
Unit and API integration tests for JalSetu Household Water Charge Billing,
Tariff Configuration, Payments (Cash/UPI), Partial Payments, Receipts,
Defaulter List, Privacy Masking, Dashboard Analytics, CSV Export, and Reminders.
"""

import pytest
from datetime import date
from fastapi.testclient import TestClient

def test_get_and_update_tariff(client: TestClient, admin_token: str, resident_token: str):
    # 1. Anonymous or authenticated user gets tariff
    res = client.get("/api/v1/billing/tariff")
    assert res.status_code == 200
    data = res.json()
    assert "monthly_rate" in data
    assert "annual_supply_cost" in data
    assert data["monthly_rate"] == 60.0

    # 2. Resident cannot modify tariff (403)
    res = client.put(
        "/api/v1/billing/tariff",
        headers={"Authorization": f"Bearer {resident_token}"},
        json={"monthly_rate": 75.0}
    )
    assert res.status_code == 403

    # 3. Admin modifies tariff
    res = client.put(
        "/api/v1/billing/tariff",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "tariff_name": "Updated 2025 Tariff",
            "monthly_rate": 75.0,
            "annual_supply_cost": 600000.0,
            "due_days": 20
        }
    )
    assert res.status_code == 200
    updated = res.json()
    assert updated["monthly_rate"] == 75.0
    assert updated["annual_supply_cost"] == 600000.0
    assert updated["due_days"] == 20

def test_monthly_bill_run_generation(client: TestClient, officer_token: str, resident_token: str):
    # Resident cannot run bill generation (403)
    res = client.post(
        "/api/v1/billing/generate",
        headers={"Authorization": f"Bearer {resident_token}"},
        json={"billing_month": 12, "billing_year": 2024}
    )
    assert res.status_code == 403

    # Officer executes bill run for December 2024
    res = client.post(
        "/api/v1/billing/generate",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"billing_month": 12, "billing_year": 2024, "due_days": 15}
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["bills_generated"] > 0
    assert data["billing_period"] == "2024-12"

    # Query generated bills
    res_bills = client.get("/api/v1/billing/bills?billing_month=12&billing_year=2024")
    assert res_bills.status_code == 200
    bills = res_bills.json()
    assert len(bills) == data["bills_generated"]
    assert all(b["billing_month"] == 12 for b in bills)

def test_partial_payment_handling_and_status_progression(client: TestClient, worker_token: str, officer_token: str):
    # Execute bill run for a fresh month (e.g. January 2025)
    client.post(
        "/api/v1/billing/generate",
        headers={"Authorization": f"Bearer {officer_token}"},
        json={"billing_month": 1, "billing_year": 2025}
    )

    # Fetch bills for Jan 2025
    bills = client.get("/api/v1/billing/bills?billing_month=1&billing_year=2025").json()
    assert len(bills) > 0
    target_bill = bills[0]
    bill_id = target_bill["id"]
    total_due = target_bill["amount_due"]

    assert target_bill["status"] == "unpaid"
    assert target_bill["amount_paid"] == 0.0

    # Step 1: Make a PARTIAL payment (half the amount)
    partial_amount = round(total_due / 2.0, 2)
    pay_res1 = client.post(
        "/api/v1/billing/payments",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={
            "bill_id": bill_id,
            "amount_paid": partial_amount,
            "payment_mode": "cash",
            "notes": "First partial payment via cash"
        }
    )
    assert pay_res1.status_code == 200
    pay_data1 = pay_res1.json()
    assert pay_data1["amount_paid"] == partial_amount
    assert pay_data1["receipt_number"].startswith("RCP-")

    # Verify bill status updated to partially_paid
    bill_check1 = client.get(f"/api/v1/billing/bills/{bill_id}").json()
    assert bill_check1["status"] == "partially_paid"
    assert bill_check1["amount_paid"] == partial_amount
    assert bill_check1["balance_due"] == round(total_due - partial_amount, 2)

    # Step 2: Make the REMAINING payment via UPI
    remaining_balance = bill_check1["balance_due"]
    pay_res2 = client.post(
        "/api/v1/billing/payments",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={
            "bill_id": bill_id,
            "amount_paid": remaining_balance,
            "payment_mode": "upi",
            "upi_reference": "UPI/TEST/9876543210",
            "notes": "Remaining balance cleared via UPI"
        }
    )
    assert pay_res2.status_code == 200
    pay_data2 = pay_res2.json()
    assert pay_data2["payment_mode"] == "upi"
    assert pay_data2["upi_reference"] == "UPI/TEST/9876543210"

    # Verify bill status updated to paid and balance is 0
    bill_check2 = client.get(f"/api/v1/billing/bills/{bill_id}").json()
    assert bill_check2["status"] == "paid"
    assert bill_check2["amount_paid"] == total_due
    assert bill_check2["balance_due"] == 0.0

def test_payment_receipt_details(client: TestClient, worker_token: str):
    # Get any bill
    bills = client.get("/api/v1/billing/bills?status=unpaid").json()
    if not bills:
        bills = client.get("/api/v1/billing/bills").json()
    
    target_bill = bills[0]
    pay_res = client.post(
        "/api/v1/billing/payments",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={
            "bill_id": target_bill["id"],
            "amount_paid": 25.0,
            "payment_mode": "cash"
        }
    )
    rcp_num = pay_res.json()["receipt_number"]

    # Retrieve receipt
    res = client.get(f"/api/v1/billing/receipts/{rcp_num}")
    assert res.status_code == 200
    rcp = res.json()
    assert rcp["receipt_number"] == rcp_num
    assert rcp["amount_paid"] == 25.0
    assert rcp["panchayat_name"] == "Karasangal Gram Panchayat"
    assert rcp["block_name"] == "Kundrathur"
    assert "house_id" in rcp
    assert "bill_number" in rcp

def test_defaulters_list_and_privacy_masking(client: TestClient, officer_token: str, resident_token: str):
    # 1. Public / Resident query -> Names MUST be masked
    res_pub = client.get("/api/v1/billing/defaulters")
    assert res_pub.status_code == 200
    defaulters_pub = res_pub.json()
    assert len(defaulters_pub) > 0
    for d in defaulters_pub:
        assert d["is_name_masked"] is True
        assert "*" in d["resident_name"]
        assert d["outstanding_balance"] > 0

    # 2. Officer query -> Names MUST be unmasked
    res_off = client.get(
        "/api/v1/billing/defaulters",
        headers={"Authorization": f"Bearer {officer_token}"}
    )
    assert res_off.status_code == 200
    defaulters_off = res_off.json()
    assert len(defaulters_off) > 0
    for d in defaulters_off:
        assert d["is_name_masked"] is False
        assert "*" not in d["resident_name"]

def test_dashboard_kpis_and_recovery_calculation(client: TestClient):
    res = client.get("/api/v1/billing/dashboard")
    assert res.status_code == 200
    data = res.json()

    assert data["panchayat_name"] == "Karasangal Gram Panchayat"
    assert data["total_billed_amount"] > 0
    assert data["total_collected_amount"] > 0
    assert data["annual_supply_cost"] > 0

    # Test Recovery % formula: (total_collected / annual_supply_cost) * 100
    expected_recovery = round((data["total_collected_amount"] / data["annual_supply_cost"]) * 100, 2)
    assert data["recovery_against_annual_supply_cost_pct"] == expected_recovery

    # Test Collection efficiency formula: (total_collected / total_billed) * 100
    expected_eff = round((data["total_collected_amount"] / data["total_billed_amount"]) * 100, 2)
    assert data["collection_efficiency_pct"] == expected_eff

    # Ward summaries
    assert len(data["ward_summaries"]) == 6
    for ws in data["ward_summaries"]:
        assert 1 <= ws["ward_no"] <= 6
        assert ws["total_arrears"] >= 0

    # Monthly trends
    assert len(data["monthly_trends"]) >= 3

def test_csv_export_billing_and_defaulters(client: TestClient, officer_token: str):
    # 1. Export full billing register
    res_reg = client.get("/api/v1/billing/export-csv?report_type=register")
    assert res_reg.status_code == 200
    assert "text/csv" in res_reg.headers["content-type"]
    assert "Bill Number" in res_reg.text
    assert "House ID" in res_reg.text

    # 2. Export defaulters list
    res_def = client.get("/api/v1/billing/export-csv?report_type=defaulters")
    assert res_def.status_code == 200
    assert "text/csv" in res_def.headers["content-type"]
    assert "Outstanding Balance" in res_def.text

def test_sms_whatsapp_reminders_stub(client: TestClient, worker_token: str):
    # Send reminders to all defaulters in English
    res_en = client.post(
        "/api/v1/billing/reminders",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={"all_defaulters": True, "channel": "sms", "language": "en"}
    )
    assert res_en.status_code == 200
    data_en = res_en.json()
    assert data_en["total_sent"] > 0
    assert data_en["channel"] == "sms"
    assert "Karasangal Gram Panchayat" in data_en["dispatched_reminders"][0]["message_text"]

    # Send WhatsApp reminders in Tamil
    res_ta = client.post(
        "/api/v1/billing/reminders",
        headers={"Authorization": f"Bearer {worker_token}"},
        json={"all_defaulters": True, "channel": "whatsapp", "language": "ta"}
    )
    assert res_ta.status_code == 200
    data_ta = res_ta.json()
    assert data_ta["channel"] == "whatsapp"
    assert "Karasangal Gram Panchayat" in data_ta["dispatched_reminders"][0]["message_text"]
    assert "கிராம ஊராட்சி" in data_ta["dispatched_reminders"][0]["message_text"] or "குடிநீர்" in data_ta["dispatched_reminders"][0]["message_text"]
