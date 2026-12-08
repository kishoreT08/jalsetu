"""
JalSetu - Household Water Charge Billing & Revenue Management API
Features:
- Configurable tariff and annual supply cost benchmark
- Monthly bill generation ("bill run") for all tap-connected households
- Payment recording (Cash / UPI reference) with partial payment handling
- Printable / downloadable payment receipts
- Defaulter list with outstanding arrears & months overdue
- Executive & public billing dashboard: billed vs collected, recovery % against annual supply cost, ward-wise defaulters, monthly trend chart
- Citizen Privacy Shield: Officers see names, public/residents see House IDs only
- CSV export of billing register and defaulters
- Automated reminder messages (SMS / WhatsApp stubbed service)
"""

import io
import csv
import uuid
from datetime import datetime, date, timedelta
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, or_

from app.core.database import get_db
from app.models.models import (
    GramPanchayat, User, Household, WaterTariffConfig,
    HouseholdWaterBill, HouseholdWaterPayment, BillingReminderLog, UserRole
)
from app.schemas.schemas import (
    WaterTariffConfigResponse, WaterTariffConfigUpdate,
    BillGenerateRequest, HouseholdWaterBillResponse,
    WaterPaymentCreate, HouseholdWaterPaymentResponse,
    PaymentReceiptResponse, DefaulterHouseholdResponse,
    BillingSummaryResponse, WardDefaulterSummary, MonthlyBillingTrend,
    BillingReminderRequest, BillingReminderResponse
)
from app.api.deps import get_current_user_optional, require_roles, forbid_higher_role_household_pii
from app.core.tenant import (
    TenantContext,
    get_tenant_context,
    require_authenticated_tenant,
    scoped_query,
    get_scoped_or_404,
)
from app.services.audit_service import log_audit_event
from app.services.notification_service import dispatch_reminder_stub

router = APIRouter()

def mask_name(name: str) -> str:
    """Masks personal resident names for public transparency (e.g., 'K. Murugan' -> 'K. M*****n')."""
    if not name:
        return ""
    parts = name.split()
    masked_parts = []
    for part in parts:
        if len(part) <= 2:
            masked_parts.append(part[0] + "*")
        else:
            masked_parts.append(part[0] + "*" * (len(part) - 2) + part[-1])
    return " ".join(masked_parts)

def get_or_create_tariff(db: Session, gp_id: int, gp_name: Optional[str] = None) -> WaterTariffConfig:
    tariff = db.query(WaterTariffConfig).filter(WaterTariffConfig.gp_id == gp_id).first()
    if not tariff:
        resolved_name = gp_name
        if not resolved_name:
            gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
            resolved_name = gp.name if gp else f"GP #{gp_id}"
        tariff = WaterTariffConfig(
            gp_id=gp_id,
            tariff_name=f"{resolved_name} Standard Domestic Water Tariff",
            monthly_rate=60.0,
            commercial_rate=150.0,
            annual_supply_cost=540000.0,
            due_days=15,
            is_active=True
        )
        db.add(tariff)
        db.commit()
        db.refresh(tariff)
    return tariff

# ----------------------------------------------------
# 1. Tariff Configuration
# ----------------------------------------------------
@router.get("/tariff", response_model=WaterTariffConfigResponse)
def get_tariff_config(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Returns active tariff settings and annual supply cost benchmark."""
    return get_or_create_tariff(db, tenant.gp_id, tenant.gp_name)

@router.put("/tariff", response_model=WaterTariffConfigResponse)
def update_tariff_config(
    payload: WaterTariffConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """Updates water tariff and annual supply cost. Authorized for Officers and Admins."""
    tariff = get_or_create_tariff(db, tenant.gp_id, tenant.gp_name)
    old_values = {
        "monthly_rate": tariff.monthly_rate,
        "annual_supply_cost": tariff.annual_supply_cost,
        "due_days": tariff.due_days
    }

    if payload.tariff_name is not None:
        tariff.tariff_name = payload.tariff_name
    if payload.monthly_rate is not None:
        tariff.monthly_rate = payload.monthly_rate
    if payload.commercial_rate is not None:
        tariff.commercial_rate = payload.commercial_rate
    if payload.annual_supply_cost is not None:
        tariff.annual_supply_cost = payload.annual_supply_cost
    if payload.due_days is not None:
        tariff.due_days = payload.due_days
    if payload.is_active is not None:
        tariff.is_active = payload.is_active

    tariff.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(tariff)

    log_audit_event(
        db=db,
        action="UPDATE_TARIFF",
        entity_type="water_tariff_config",
        entity_id=str(tariff.id),
        performed_by=current_user,
        old_values=old_values,
        new_values={
            "monthly_rate": tariff.monthly_rate,
            "annual_supply_cost": tariff.annual_supply_cost,
            "due_days": tariff.due_days
        }
    )
    return tariff

# ----------------------------------------------------
# 2. Monthly Bill Run (Generate Bills for All Households)
# ----------------------------------------------------
@router.post("/generate", response_model=Dict[str, Any])
def generate_monthly_bills(
    payload: BillGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """
    Executes a monthly bill run for the active Gram Panchayat.
    Iterates through all tap-connected households, calculates current monthly tariff plus
    unpaid arrears from prior billing periods, and creates formal bills.
    """
    tariff = get_or_create_tariff(db, tenant.gp_id, tenant.gp_name)
    rate = tariff.monthly_rate
    due_days = payload.due_days or tariff.due_days

    # Filter households with tap connection in active GP
    query = scoped_query(db, Household, tenant.gp_id).filter(Household.has_tap_connection == True)
    if payload.ward_no:
        query = query.filter(Household.ward_no == payload.ward_no)
    
    households = query.all()
    if not households:
        return {
            "status": "warning",
            "message": "No tap-connected households found to generate bills.",
            "bills_generated": 0,
            "total_billed_amount": 0.0
        }

    bill_date = date.today()
    due_date = bill_date + timedelta(days=due_days)

    generated_count = 0
    skipped_count = 0
    total_amount = 0.0

    for h in households:
        # Check if bill already exists for this household in this period
        existing = db.query(HouseholdWaterBill).filter(
            HouseholdWaterBill.household_id == h.id,
            HouseholdWaterBill.billing_month == payload.billing_month,
            HouseholdWaterBill.billing_year == payload.billing_year
        ).first()

        if existing:
            skipped_count += 1
            continue

        # Calculate previous unpaid arrears for this household
        prior_bills = db.query(HouseholdWaterBill).filter(
            HouseholdWaterBill.household_id == h.id,
            or_(
                HouseholdWaterBill.billing_year < payload.billing_year,
                (HouseholdWaterBill.billing_year == payload.billing_year) & (HouseholdWaterBill.billing_month < payload.billing_month)
            ),
            HouseholdWaterBill.status != "paid"
        ).all()

        prior_arrears = sum(b.balance_due for b in prior_bills)
        amount_due = round(rate + prior_arrears, 2)
        bill_num = f"WB-{payload.billing_year}{payload.billing_month:02d}-{h.house_id}"

        new_bill = HouseholdWaterBill(
            gp_id=tenant.gp_id,
            household_id=h.id,
            bill_number=bill_num,
            billing_month=payload.billing_month,
            billing_year=payload.billing_year,
            bill_date=bill_date,
            due_date=due_date,
            tariff_rate=rate,
            arrears_amount=round(prior_arrears, 2),
            amount_due=amount_due,
            amount_paid=0.0,
            balance_due=amount_due,
            status="unpaid",
            created_at=datetime.utcnow()
        )
        db.add(new_bill)
        generated_count += 1
        total_amount += amount_due

    db.commit()

    log_audit_event(
        db=db,
        action="BILL_RUN",
        entity_type="household_water_bills",
        entity_id=f"{payload.billing_year}-{payload.billing_month:02d}",
        performed_by=current_user,
        new_values={
            "month": payload.billing_month,
            "year": payload.billing_year,
            "bills_generated": generated_count,
            "total_amount": total_amount
        }
    )

    return {
        "status": "success",
        "message": f"Bill run completed: {generated_count} bills generated ({skipped_count} skipped/already existed).",
        "billing_period": f"{payload.billing_year}-{payload.billing_month:02d}",
        "bills_generated": generated_count,
        "skipped_count": skipped_count,
        "tariff_rate": rate,
        "total_billed_amount": round(total_amount, 2)
    }

# ----------------------------------------------------
# 3. List & Query Bills
# ----------------------------------------------------
@router.get("/bills", response_model=List[HouseholdWaterBillResponse])
def get_bills(
    ward_no: Optional[int] = Query(None),
    status: Optional[str] = Query(None, description="'unpaid', 'partially_paid', or 'paid'"),
    billing_month: Optional[int] = Query(None),
    billing_year: Optional[int] = Query(None),
    house_id: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=2000),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Returns bills list with privacy enforcement scoped to active GP:
    - Officers/Admins see resident names.
    - Public/Residents see House IDs with masked names.
    """
    forbid_higher_role_household_pii(current_user)
    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]

    query = scoped_query(db, HouseholdWaterBill, tenant.gp_id).join(
        Household, HouseholdWaterBill.household_id == Household.id
    ).filter(Household.gp_id == tenant.gp_id)
    if ward_no:
        query = query.filter(Household.ward_no == ward_no)
    if status:
        query = query.filter(HouseholdWaterBill.status == status)
    if billing_month:
        query = query.filter(HouseholdWaterBill.billing_month == billing_month)
    if billing_year:
        query = query.filter(HouseholdWaterBill.billing_year == billing_year)
    if house_id:
        query = query.filter(
            or_(
                Household.house_id.ilike(f"%{house_id}%"),
                Household.legacy_house_id.ilike(f"%{house_id}%"),
            )
        )

    bills = query.order_by(desc(HouseholdWaterBill.id)).offset(skip).limit(limit).all()

    results = []
    for b in bills:
        h = b.household
        display_name = h.resident_name if can_view_names else mask_name(h.resident_name)
        results.append(HouseholdWaterBillResponse(
            id=b.id,
            gp_id=b.gp_id,
            household_id=b.household_id,
            house_id=h.house_id,
            resident_name=display_name,
            is_name_masked=not can_view_names,
            ward_no=h.ward_no,
            bill_number=b.bill_number,
            billing_month=b.billing_month,
            billing_year=b.billing_year,
            billing_period=f"{b.billing_year}-{b.billing_month:02d}",
            bill_date=b.bill_date,
            due_date=b.due_date,
            tariff_rate=b.tariff_rate,
            arrears_amount=b.arrears_amount,
            amount_due=b.amount_due,
            amount_paid=b.amount_paid,
            balance_due=b.balance_due,
            status=b.status,
            created_at=b.created_at
        ))
    return results

@router.get("/bills/{bill_id}", response_model=HouseholdWaterBillResponse)
def get_bill_by_id(
    bill_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    tenant: TenantContext = Depends(get_tenant_context),
):
    forbid_higher_role_household_pii(current_user)
    bill = get_scoped_or_404(db, HouseholdWaterBill, bill_id, tenant.gp_id, label="Bill")

    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]
    h = bill.household
    display_name = h.resident_name if can_view_names else mask_name(h.resident_name)

    return HouseholdWaterBillResponse(
        id=bill.id,
        gp_id=bill.gp_id,
        household_id=bill.household_id,
        house_id=h.house_id,
        resident_name=display_name,
        is_name_masked=not can_view_names,
        ward_no=h.ward_no,
        bill_number=bill.bill_number,
        billing_month=bill.billing_month,
        billing_year=bill.billing_year,
        billing_period=f"{bill.billing_year}-{bill.billing_month:02d}",
        bill_date=bill.bill_date,
        due_date=bill.due_date,
        tariff_rate=bill.tariff_rate,
        arrears_amount=bill.arrears_amount,
        amount_due=bill.amount_due,
        amount_paid=bill.amount_paid,
        balance_due=bill.balance_due,
        status=bill.status,
        created_at=bill.created_at
    )

# ----------------------------------------------------
# 4. Record Payment (Cash / UPI with Partial Payments)
# ----------------------------------------------------
@router.post("/payments", response_model=HouseholdWaterPaymentResponse)
def record_payment(
    payload: WaterPaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """
    Records a payment for a household water bill within the active GP.
    Handles partial payments gracefully:
    - If amount_paid < balance_due: status becomes 'partially_paid'.
    - If payment clears total amount: status becomes 'paid'.
    Generates unique receipt number and payment transaction reference.
    """
    bill = get_scoped_or_404(db, HouseholdWaterBill, payload.bill_id, tenant.gp_id, label="Bill")

    if bill.status == "paid" and bill.balance_due <= 0:
        raise HTTPException(status_code=400, detail="Bill is already fully paid.")

    if payload.amount_paid <= 0:
        raise HTTPException(status_code=400, detail="Payment amount must be greater than zero.")

    # Calculate payment handling
    prior_paid = bill.amount_paid
    new_total_paid = round(prior_paid + payload.amount_paid, 2)
    new_balance = max(0.0, round(bill.amount_due - new_total_paid, 2))

    # Update bill state
    bill.amount_paid = new_total_paid
    bill.balance_due = new_balance
    if new_balance == 0.0:
        bill.status = "paid"
    else:
        bill.status = "partially_paid"

    # Generate unique payment reference & receipt number
    today_str = date.today().strftime("%Y%m")
    unique_suffix = uuid.uuid4().hex[:6].upper()
    pay_ref = f"PAY-{today_str}-{unique_suffix}"

    payment_count = db.query(HouseholdWaterPayment).count() + 1
    receipt_num = f"RCP-{tenant.gp_code}-{today_str}-{payment_count:04d}"
    while db.query(HouseholdWaterPayment).filter(HouseholdWaterPayment.receipt_number == receipt_num).first():
        payment_count += 1
        receipt_num = f"RCP-{tenant.gp_code}-{today_str}-{payment_count:04d}"

    payment = HouseholdWaterPayment(
        gp_id=tenant.gp_id,
        bill_id=bill.id,
        household_id=bill.household_id,
        payment_reference=pay_ref,
        receipt_number=receipt_num,
        payment_mode=payload.payment_mode,
        upi_reference=payload.upi_reference,
        amount_paid=payload.amount_paid,
        payment_date=date.today(),
        collected_by_id=current_user.id,
        notes=payload.notes,
        created_at=datetime.utcnow()
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    log_audit_event(
        db=db,
        action="RECORD_PAYMENT",
        entity_type="household_water_payments",
        entity_id=receipt_num,
        performed_by=current_user,
        new_values={
            "bill_number": bill.bill_number,
            "amount_paid": payload.amount_paid,
            "payment_mode": payload.payment_mode,
            "remaining_balance": new_balance,
            "bill_status": bill.status
        }
    )

    return HouseholdWaterPaymentResponse(
        id=payment.id,
        bill_id=payment.bill_id,
        household_id=payment.household_id,
        house_id=bill.household.house_id,
        payment_reference=payment.payment_reference,
        receipt_number=payment.receipt_number,
        payment_mode=payment.payment_mode,
        upi_reference=payment.upi_reference,
        amount_paid=payment.amount_paid,
        payment_date=payment.payment_date,
        collected_by_id=payment.collected_by_id,
        collected_by_name=current_user.full_name,
        notes=payment.notes,
        created_at=payment.created_at
    )

# ----------------------------------------------------
# 5. Printable Receipt
# ----------------------------------------------------
@router.get("/receipts/{receipt_number}", response_model=PaymentReceiptResponse)
def get_payment_receipt(
    receipt_number: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    tenant: TenantContext = Depends(get_tenant_context),
):
    forbid_higher_role_household_pii(current_user)
    payment = scoped_query(db, HouseholdWaterPayment, tenant.gp_id).filter(
        HouseholdWaterPayment.receipt_number == receipt_number
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Receipt not found")

    bill = payment.bill
    h = payment.household

    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]
    display_name = h.resident_name if can_view_names else mask_name(h.resident_name)

    collector_name = payment.collected_by.full_name if payment.collected_by else "Panchayat Field Staff"

    return PaymentReceiptResponse(
        receipt_number=payment.receipt_number,
        payment_reference=payment.payment_reference,
        payment_date=payment.payment_date,
        payment_mode=payment.payment_mode,
        upi_reference=payment.upi_reference,
        amount_paid=payment.amount_paid,
        bill_number=bill.bill_number,
        billing_period=f"{bill.billing_year}-{bill.billing_month:02d}",
        household_id=h.id,
        house_id=h.house_id,
        resident_name=display_name,
        is_name_masked=not can_view_names,
        ward_no=h.ward_no,
        bill_amount_due=bill.amount_due,
        previous_paid=round(bill.amount_paid - payment.amount_paid, 2),
        current_paid=payment.amount_paid,
        balance_remaining=bill.balance_due,
        bill_status=bill.status,
        collected_by_name=collector_name,
        panchayat_name=tenant.gp_name,
        block_name=tenant.block_name,
        district_name=tenant.district_name
    )

# ----------------------------------------------------
# 6. Defaulters List
# ----------------------------------------------------
@router.get("/defaulters", response_model=List[DefaulterHouseholdResponse])
def get_defaulter_list(
    ward_no: Optional[int] = Query(None),
    min_months_overdue: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Returns households with outstanding balance > 0 in the active GP.
    Privacy Rule: Officers/Admins see names; public/residents see House IDs only.
    """
    forbid_higher_role_household_pii(current_user)
    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]

    # Find all unpaid/partially paid bills in active GP
    unpaid_bills = scoped_query(db, HouseholdWaterBill, tenant.gp_id).filter(
        HouseholdWaterBill.status != "paid",
        HouseholdWaterBill.balance_due > 0
    ).all()

    # Group by household
    hh_map: Dict[int, List[HouseholdWaterBill]] = {}
    for b in unpaid_bills:
        hh_map.setdefault(b.household_id, []).append(b)

    results = []
    today = date.today()

    for hh_id, bills in hh_map.items():
        household = scoped_query(db, Household, tenant.gp_id).filter(Household.id == hh_id).first()
        if not household:
            continue
        if ward_no and household.ward_no != ward_no:
            continue

        total_due = sum(b.amount_due for b in bills)
        total_paid = sum(b.amount_paid for b in bills)
        balance = round(sum(b.balance_due for b in bills), 2)
        oldest_due = min(b.due_date for b in bills)
        latest_bill_obj = max(bills, key=lambda x: (x.billing_year, x.billing_month))
        latest_bill = latest_bill_obj.bill_number
        latest_bill_id = latest_bill_obj.id

        # Months overdue calculation
        months_overdue = max(1, len(bills))
        if isinstance(min_months_overdue, int) and months_overdue < min_months_overdue:
            continue

        display_name = household.resident_name if can_view_names else mask_name(household.resident_name)

        results.append(DefaulterHouseholdResponse(
            household_id=household.id,
            house_id=household.house_id,
            resident_name=display_name,
            is_name_masked=not can_view_names,
            ward_no=household.ward_no,
            has_tap_connection=household.has_tap_connection,
            unpaid_bills_count=len(bills),
            total_billed=round(total_due, 2),
            total_paid=round(total_paid, 2),
            outstanding_balance=balance,
            latest_bill_number=latest_bill,
            latest_bill_id=latest_bill_id,
            oldest_due_date=oldest_due,
            months_overdue=months_overdue
        ))

    # Sort by outstanding balance descending
    results.sort(key=lambda x: x.outstanding_balance, reverse=True)
    return results

# ----------------------------------------------------
# 7. Billing Dashboard Analytics
# ----------------------------------------------------
@router.get("/dashboard", response_model=BillingSummaryResponse)
def get_billing_dashboard(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Returns high-level KPI indicators for the active Gram Panchayat:
    - Billed vs Collected
    - Recovery % against annual water supply cost
    - Collection efficiency %
    - Ward-wise breakdown
    - Monthly trends
    """
    tariff = get_or_create_tariff(db, tenant.gp_id, tenant.gp_name)

    total_households = scoped_query(db, Household, tenant.gp_id).count()
    tap_count = scoped_query(db, Household, tenant.gp_id).filter(Household.has_tap_connection == True).count()

    all_bills = scoped_query(db, HouseholdWaterBill, tenant.gp_id).all()
    
    total_billed = sum(b.amount_due for b in all_bills)
    total_collected = sum(b.amount_paid for b in all_bills)
    total_outstanding = sum(b.balance_due for b in all_bills)

    paid_count = sum(1 for b in all_bills if b.status == "paid")
    partially_paid_count = sum(1 for b in all_bills if b.status == "partially_paid")
    unpaid_count = sum(1 for b in all_bills if b.status == "unpaid")

    # Collection Efficiency = Total Collected / Total Billed
    coll_eff = round((total_collected / total_billed * 100), 2) if total_billed > 0 else 0.0

    # Recovery % against Annual Supply Cost = Total Collected / Annual Supply Cost
    annual_cost = tariff.annual_supply_cost or 540000.0
    recovery_against_supply = round((total_collected / annual_cost * 100), 2) if annual_cost > 0 else 0.0

    # Unique defaulter households
    defaulter_hh_ids = set(b.household_id for b in all_bills if b.status != "paid" and b.balance_due > 0)

    # Ward-wise breakdown
    wards = (
        db.query(Household.ward_no)
        .filter(Household.gp_id == tenant.gp_id)
        .distinct()
        .order_by(Household.ward_no)
        .all()
    )
    ward_summaries: List[WardDefaulterSummary] = []

    for (w_no,) in wards:
        w_hhs = scoped_query(db, Household, tenant.gp_id).filter(Household.ward_no == w_no).all()
        w_hh_count = len(w_hhs)
        w_tap_count = sum(1 for h in w_hhs if h.has_tap_connection)
        
        w_bills = [b for b in all_bills if b.household and b.household.ward_no == w_no]
        w_billed = sum(b.amount_due for b in w_bills)
        w_collected = sum(b.amount_paid for b in w_bills)
        w_arrears = sum(b.balance_due for b in w_bills)

        w_defaulters = set(b.household_id for b in w_bills if b.status != "paid" and b.balance_due > 0)
        w_defaulters_count = len(w_defaulters)

        def_rate = round((w_defaulters_count / w_tap_count * 100), 1) if w_tap_count > 0 else 0.0
        rec_rate = round((w_collected / w_billed * 100), 1) if w_billed > 0 else 0.0

        ward_summaries.append(WardDefaulterSummary(
            ward_no=w_no,
            total_households=w_hh_count,
            tap_connections=w_tap_count,
            defaulters_count=w_defaulters_count,
            defaulter_rate_pct=def_rate,
            total_billed=round(w_billed, 2),
            total_collected=round(w_collected, 2),
            total_arrears=round(w_arrears, 2),
            recovery_rate_pct=rec_rate
        ))

    # Monthly trends (Past 6 months or all billing months in DB)
    periods = db.query(
        HouseholdWaterBill.billing_year,
        HouseholdWaterBill.billing_month
    ).filter(
        HouseholdWaterBill.gp_id == tenant.gp_id
    ).distinct().order_by(
        HouseholdWaterBill.billing_year,
        HouseholdWaterBill.billing_month
    ).all()

    monthly_trends: List[MonthlyBillingTrend] = []
    for y, m in periods:
        p_bills = [b for b in all_bills if b.billing_year == y and b.billing_month == m]
        p_billed = sum(b.amount_due for b in p_bills)
        p_collected = sum(b.amount_paid for b in p_bills)
        p_balance = sum(b.balance_due for b in p_bills)
        p_rec = round((p_collected / p_billed * 100), 1) if p_billed > 0 else 0.0
        p_paid_count = sum(1 for b in p_bills if b.status == "paid")

        monthly_trends.append(MonthlyBillingTrend(
            month_year=f"{y}-{m:02d}",
            billing_year=y,
            billing_month=m,
            total_billed=round(p_billed, 2),
            total_collected=round(p_collected, 2),
            total_balance=round(p_balance, 2),
            recovery_pct=p_rec,
            bills_count=len(p_bills),
            paid_count=p_paid_count
        ))

    return BillingSummaryResponse(
        panchayat_name=tenant.gp_name,
        tariff_monthly_rate=tariff.monthly_rate,
        annual_supply_cost=annual_cost,
        total_households=total_households,
        tap_connections_count=tap_count,
        total_bills_generated=len(all_bills),
        total_billed_amount=round(total_billed, 2),
        total_collected_amount=round(total_collected, 2),
        total_outstanding_amount=round(total_outstanding, 2),
        collection_efficiency_pct=coll_eff,
        recovery_against_annual_supply_cost_pct=recovery_against_supply,
        defaulter_households_count=len(defaulter_hh_ids),
        paid_bills_count=paid_count,
        partially_paid_bills_count=partially_paid_count,
        unpaid_bills_count=unpaid_count,
        ward_summaries=ward_summaries,
        monthly_trends=monthly_trends
    )

# ----------------------------------------------------
# 8. CSV Export (Billing & Defaulters Register)
# ----------------------------------------------------
@router.get("/export-csv")
def export_billing_csv(
    report_type: str = Query("register", description="'register' or 'defaulters'"),
    ward_no: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Exports billing register or defaulters list for active GP as downloadable CSV.
    Enforces privacy masking: names are masked unless requested by officer/admin.
    """
    forbid_higher_role_household_pii(current_user)
    can_view_names = current_user is not None and current_user.role in [
        UserRole.PANCHAYAT_OFFICER.value,
        UserRole.ADMIN.value
    ]

    output = io.StringIO()
    writer = csv.writer(output)
    gp_slug = (tenant.gp_code or "gp").lower()

    if report_type == "defaulters":
        writer.writerow([
            "Gram Panchayat", "Ward No", "House ID", "Resident Name (Masked for Public)",
            "Unpaid Bills Count", "Months Overdue", "Total Billed (INR)",
            "Total Paid (INR)", "Outstanding Balance (INR)", "Latest Bill No"
        ])
        
        # Get defaulter data
        defaulters = get_defaulter_list(
            ward_no=ward_no, min_months_overdue=None, db=db, current_user=current_user, tenant=tenant
        )
        for d in defaulters:
            writer.writerow([
                tenant.gp_name,
                d.ward_no,
                d.house_id,
                d.resident_name,
                d.unpaid_bills_count,
                d.months_overdue,
                f"{d.total_billed:.2f}",
                f"{d.total_paid:.2f}",
                f"{d.outstanding_balance:.2f}",
                d.latest_bill_number
            ])
        filename = f"{gp_slug}_water_defaulters_{date.today().strftime('%Y%m%d')}.csv"
    else:
        # Full billing register
        writer.writerow([
            "Bill Number", "House ID", "Ward No", "Resident Name",
            "Billing Period", "Bill Date", "Due Date", "Tariff Rate",
            "Arrears", "Total Due", "Amount Paid", "Balance Due", "Status"
        ])

        query = scoped_query(db, HouseholdWaterBill, tenant.gp_id).join(
            Household, HouseholdWaterBill.household_id == Household.id
        ).filter(Household.gp_id == tenant.gp_id)
        if ward_no:
            query = query.filter(Household.ward_no == ward_no)
        bills = query.order_by(desc(HouseholdWaterBill.id)).all()

        for b in bills:
            h = b.household
            display_name = h.resident_name if can_view_names else mask_name(h.resident_name)
            writer.writerow([
                b.bill_number,
                h.house_id,
                h.ward_no,
                display_name,
                f"{b.billing_year}-{b.billing_month:02d}",
                b.bill_date.isoformat(),
                b.due_date.isoformat(),
                f"{b.tariff_rate:.2f}",
                f"{b.arrears_amount:.2f}",
                f"{b.amount_due:.2f}",
                f"{b.amount_paid:.2f}",
                f"{b.balance_due:.2f}",
                b.status
            ])
        filename = f"{gp_slug}_water_billing_register_{date.today().strftime('%Y%m%d')}.csv"

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode('utf-8-sig')),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

# ----------------------------------------------------
# 9. Automated Reminder Notifications (SMS / WhatsApp)
# ----------------------------------------------------
@router.post("/reminders", response_model=BillingReminderResponse)
def send_billing_reminders(
    payload: BillingReminderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """
    Sends automated SMS or WhatsApp reminder messages to defaulters within the active GP.
    Stubs the telecom/WhatsApp gateway and records delivery log in the database.
    """
    target_bills: List[HouseholdWaterBill] = []

    if payload.bill_ids:
        target_bills = scoped_query(db, HouseholdWaterBill, tenant.gp_id).filter(
            HouseholdWaterBill.id.in_(payload.bill_ids)
        ).all()
    elif payload.all_defaulters:
        target_bills = scoped_query(db, HouseholdWaterBill, tenant.gp_id).filter(
            HouseholdWaterBill.status != "paid",
            HouseholdWaterBill.balance_due > 0
        ).all()
    else:
        raise HTTPException(status_code=400, detail="Specify bill_ids or set all_defaulters=True")

    if not target_bills:
        return BillingReminderResponse(
            total_sent=0,
            channel=payload.channel,
            language=payload.language,
            dispatched_reminders=[]
        )

    dispatched = []
    for b in target_bills:
        h = b.household
        phone = "+91-94440" + str(10000 + (h.id % 90000))

        dispatch_res = dispatch_reminder_stub(
            recipient_phone=phone,
            recipient_name=h.resident_name,
            house_id=h.house_id,
            bill_number=b.bill_number,
            amount_due=b.balance_due,
            due_date=b.due_date.strftime("%d-%b-%Y"),
            channel=payload.channel,
            language=payload.language,
            gp_name=tenant.gp_name,
        )

        reminder_log = BillingReminderLog(
            gp_id=tenant.gp_id,
            bill_id=b.id,
            household_id=h.id,
            channel=payload.channel,
            recipient_phone=phone,
            recipient_name=h.resident_name,
            message_text=dispatch_res["message_text"],
            provider_status=dispatch_res["status"],
            sent_at=datetime.utcnow()
        )
        db.add(reminder_log)
        dispatched.append(dispatch_res)

    db.commit()

    log_audit_event(
        db=db,
        action="SEND_REMINDERS",
        entity_type="billing_reminder_logs",
        entity_id=payload.channel,
        performed_by=current_user,
        new_values={
            "channel": payload.channel,
            "language": payload.language,
            "reminders_count": len(dispatched)
        }
    )

    return BillingReminderResponse(
        total_sent=len(dispatched),
        channel=payload.channel,
        language=payload.language,
        dispatched_reminders=dispatched
    )

@router.get("/reminders", response_model=List[Dict[str, Any]])
def get_reminder_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """Returns log of dispatched SMS / WhatsApp billing reminders for the active GP."""
    logs = scoped_query(db, BillingReminderLog, tenant.gp_id).order_by(desc(BillingReminderLog.id)).limit(limit).all()
    return [
        {
            "id": l.id,
            "bill_id": l.bill_id,
            "household_id": l.household_id,
            "channel": l.channel,
            "recipient_phone": l.recipient_phone,
            "recipient_name": l.recipient_name,
            "message_text": l.message_text,
            "provider_status": l.provider_status,
            "sent_at": l.sent_at.isoformat() if l.sent_at else None
        }
        for l in logs
    ]
