from datetime import datetime, timezone, date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import (
    FtkTest, WaterSource, User, IndicatorDataPoint, Indicator,
    WaterQualityAlert, WaterTestingReminder
)
from app.schemas.schemas import (
    FtkTestCreate, FtkTestResponse,
    WaterQualityAlertResponse, WaterQualityAlertResolve,
    WaterTestingReminderCreate, WaterTestingReminderResponse,
    WaterTestingSourceStatusResponse, Ftk100PercentProgressBarResponse
)
from app.api.deps import require_roles, get_current_user_optional
from app.core.tenant import (
    TenantContext,
    get_tenant_context,
    require_authenticated_tenant,
    scoped_query,
    get_scoped_or_404,
)
from app.services.audit_service import log_audit_event
from app.services.scoring_service import recalculate_gp_metrics

router = APIRouter()

def to_naive(dt):
    if dt is None:
        return None
    if getattr(dt, 'tzinfo', None) is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt

def evaluate_water_safety(ph: float, turbidity: float, chlorine: float, coliform: bool):
    if coliform:
        return "unsafe", False
    if ph < 6.5 or ph > 8.5 or turbidity > 5.0:
        return "unsafe", False
    if chlorine < 0.2:
        return "needs_chlorination", True
    return "safe", True

# -------------------------------------------------------------------------
# 100% Progress Bar & Source Status
# -------------------------------------------------------------------------
@router.get("/progress-100", response_model=Ftk100PercentProgressBarResponse)
def get_100_percent_progress(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Returns current cycle progress towards 100% FTK testing of all functional drinking water sources in active GP.
    PAI Theme 4 Indicator 5: 100% FTK testing of drinking water sources.
    Cycle is bi-weekly / periodic (15-day active testing window).
    """
    sources = scoped_query(db, WaterSource, tenant.gp_id).filter(WaterSource.is_functional == True).all()
    total_functional = len(sources)

    # Test window: last 15 days for current cycle
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    fifteen_days_ago = now - timedelta(days=15)
    cycle_end = (now + timedelta(days=max(1, 15 - (now.day % 15)))).date()
    days_remaining = max(1, (cycle_end - now.date()).days)

    tested_count = 0
    safe_count = 0
    unsafe_count = 0
    needs_chlorination_count = 0
    overdue_count = 0

    for s in sources:
        # Check if tested in last 15 days
        latest_test = (
            scoped_query(db, FtkTest, tenant.gp_id)
            .filter(FtkTest.source_id == s.id)
            .order_by(FtkTest.test_date.desc())
            .first()
        )
        t_date = to_naive(latest_test.test_date) if latest_test else None
        if latest_test and t_date and t_date >= fifteen_days_ago:
            tested_count += 1
            if not latest_test.overall_safe:
                unsafe_count += 1
            elif latest_test.residual_chlorine_ppm < 0.2:
                needs_chlorination_count += 1
            else:
                safe_count += 1
        else:
            overdue_count += 1
            if s.water_quality_status == "unsafe":
                unsafe_count += 1
            elif s.water_quality_status == "needs_chlorination":
                needs_chlorination_count += 1
            else:
                safe_count += 1

    progress_pct = round((tested_count / total_functional * 100.0) if total_functional > 0 else 0.0, 1)
    progress_pct = min(100.0, progress_pct)

    active_alerts = scoped_query(db, WaterQualityAlert, tenant.gp_id).filter(
        WaterQualityAlert.is_resolved == False
    ).count()

    current_month_str = now.strftime("%B %Y")
    cycle_num = 1 if now.day <= 15 else 2
    cycle_name = f"Cycle {cycle_num} ({current_month_str})"

    return Ftk100PercentProgressBarResponse(
        cycle_name=cycle_name,
        total_functional_sources=total_functional,
        tested_sources_in_cycle=tested_count,
        untested_sources_in_cycle=max(0, total_functional - tested_count),
        testing_progress_percent=progress_pct,
        target_percent=100.0,
        is_100_percent_achieved=(tested_count >= total_functional),
        safe_sources_count=safe_count,
        unsafe_sources_count=unsafe_count,
        needs_chlorination_count=needs_chlorination_count,
        overdue_sources_count=overdue_count,
        active_alerts_count=active_alerts,
        cycle_end_date=cycle_end,
        days_remaining_in_cycle=days_remaining
    )

@router.get("/sources-status", response_model=List[WaterTestingSourceStatusResponse])
def get_sources_testing_status(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """
    Returns testing status, last tested date, next due date, and overdue flag for all sources in active GP.
    """
    sources = scoped_query(db, WaterSource, tenant.gp_id).order_by(WaterSource.ward_no, WaterSource.source_code).all()
    now = datetime.now(timezone.utc)
    results = []

    for s in sources:
        latest_test = (
            scoped_query(db, FtkTest, tenant.gp_id)
            .filter(FtkTest.source_id == s.id)
            .order_by(FtkTest.test_date.desc())
            .first()
        )
        total_tests = scoped_query(db, FtkTest, tenant.gp_id).filter(FtkTest.source_id == s.id).count()
        active_alerts = (
            scoped_query(db, WaterQualityAlert, tenant.gp_id)
            .filter(WaterQualityAlert.source_id == s.id, WaterQualityAlert.is_resolved == False)
            .count()
        )

        last_tested = latest_test.test_date if latest_test else s.last_tested_date
        interval_days = s.test_interval_days or 15

        if last_tested:
            # calculate due date
            next_due = (last_tested + timedelta(days=interval_days)).date()
            days_left = (next_due - now.date()).days
            is_overdue = days_left < 0
        else:
            next_due = now.date()
            days_left = -1
            is_overdue = True

        status = s.water_quality_status or "safe"
        if latest_test:
            if not latest_test.overall_safe:
                status = "unsafe"
            elif latest_test.residual_chlorine_ppm < 0.2:
                status = "needs_chlorination"
            else:
                status = "safe"

        results.append(WaterTestingSourceStatusResponse(
            source_id=s.id,
            source_code=s.source_code,
            name=s.name,
            source_type=s.source_type,
            ward_no=s.ward_no,
            is_functional=s.is_functional,
            water_quality_status=status,
            last_tested_date=last_tested,
            test_interval_days=interval_days,
            next_due_date=next_due,
            days_until_due=days_left,
            is_overdue=is_overdue,
            active_alert_count=active_alerts,
            total_tests_logged=total_tests,
            latest_ph=latest_test.ph if latest_test else None,
            latest_turbidity=latest_test.turbidity_ntu if latest_test else None,
            latest_chlorine=latest_test.residual_chlorine_ppm if latest_test else None,
            latest_coliform=latest_test.coliform_bacteria if latest_test else None
        ))
    return results

# -------------------------------------------------------------------------
# FTK Tests Log & Submit
# -------------------------------------------------------------------------
@router.get("", response_model=List[FtkTestResponse])
def get_water_tests(
    source_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """List recent FTK testing logs for the active GP."""
    query = scoped_query(db, FtkTest, tenant.gp_id)
    if source_id:
        query = query.filter(FtkTest.source_id == source_id)

    tests = query.order_by(FtkTest.test_date.desc()).offset(skip).limit(limit).all()
    results = []
    for t in tests:
        src = scoped_query(db, WaterSource, tenant.gp_id).filter(WaterSource.id == t.source_id).first()
        tester = db.query(User).filter(User.id == t.tested_by_id).first()
        results.append(FtkTestResponse(
            id=t.id,
            source_id=t.source_id,
            source_name=src.name if src else "Source",
            tested_by_id=t.tested_by_id,
            tester_name=tester.full_name if tester else "Field Worker",
            test_date=t.test_date,
            ph=t.ph,
            turbidity_ntu=t.turbidity_ntu,
            residual_chlorine_ppm=t.residual_chlorine_ppm,
            total_dissolved_solids_ppm=t.total_dissolved_solids_ppm,
            coliform_bacteria=t.coliform_bacteria,
            chemical_status=t.chemical_status,
            overall_safe=t.overall_safe,
            notes=t.notes
        ))
    return results

@router.post("", response_model=FtkTestResponse)
def log_ftk_water_test(
    payload: FtkTestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["field_worker", "panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """
    Log an FTK water test result and update PAI Indicator 5 for active GP.
    If unsafe reading is detected:
    - Creates an automatic WaterQualityAlert
    - Updates source water_quality_status
    - Logs audit event
    """
    source_id = payload.get_source_id()
    coliform = payload.get_coliform()

    source = get_scoped_or_404(db, WaterSource, source_id, tenant.gp_id, label="Water source")

    chem_status, is_safe = evaluate_water_safety(
        payload.ph,
        payload.turbidity_ntu,
        payload.residual_chlorine_ppm,
        coliform
    )

    test_now = datetime.now(timezone.utc)
    new_test = FtkTest(
        gp_id=tenant.gp_id,
        source_id=source.id,
        tested_by_id=current_user.id,
        test_date=test_now,
        ph=payload.ph,
        turbidity_ntu=payload.turbidity_ntu,
        residual_chlorine_ppm=payload.residual_chlorine_ppm,
        total_dissolved_solids_ppm=payload.total_dissolved_solids_ppm,
        coliform_bacteria=coliform,
        chemical_status=chem_status,
        overall_safe=is_safe,
        notes=payload.notes
    )
    db.add(new_test)
    db.flush()

    # Update source status and test date
    if source:
        source.last_tested_date = test_now
        source.water_quality_status = chem_status

    # Check for unsafe readings and generate alert
    alerts_created = []
    if coliform:
        alert = WaterQualityAlert(
            gp_id=tenant.gp_id,
            source_id=source.id,
            ftk_test_id=new_test.id,
            alert_type="coliform_contamination",
            severity="critical",
            parameter_name="coliform_bacteria",
            recorded_value="POSITIVE (Contaminated)",
            safe_limit="ABSENT (0 cfu/100ml)",
            title=f"CRITICAL: Microbial Contamination at {source.name}",
            message=f"H2S coliform strip test turned black/positive at {source.name}. Water is biologically unsafe for drinking.",
            remedial_action=f"1. Isolate distribution network immediately.\n2. Carry out super-chlorination using bleaching powder at 5 ppm (5 mg/L).\n3. Issue urgent boil-water advisory to all connected households in Ward {source.ward_no}.\n4. Re-test after 24 hours.",
            is_resolved=False,
            created_at=test_now
        )
        db.add(alert)
        alerts_created.append("coliform_contamination")

    if payload.ph < 6.5 or payload.ph > 8.5:
        alert = WaterQualityAlert(
            gp_id=tenant.gp_id,
            source_id=source.id,
            ftk_test_id=new_test.id,
            alert_type="ph_deviation",
            severity="high",
            parameter_name="ph",
            recorded_value=f"{payload.ph:.2f}",
            safe_limit="6.5 - 8.5",
            title=f"HIGH ALERT: pH Deviation ({payload.ph:.1f}) at {source.name}",
            message=f"pH level recorded at {payload.ph:.2f}, outside BIS 10500 safe drinking limit of 6.5 to 8.5.",
            remedial_action="Check alkaline/acid dosing systems. If acidic (<6.5), apply regulated lime treatment. Re-test source pH.",
            is_resolved=False,
            created_at=test_now
        )
        db.add(alert)
        alerts_created.append("ph_deviation")

    if payload.turbidity_ntu > 5.0:
        alert = WaterQualityAlert(
            gp_id=tenant.gp_id,
            source_id=source.id,
            ftk_test_id=new_test.id,
            alert_type="turbidity_hazard",
            severity="high",
            parameter_name="turbidity_ntu",
            recorded_value=f"{payload.turbidity_ntu:.1f} NTU",
            safe_limit="< 5.0 NTU",
            title=f"HIGH ALERT: Turbidity Exceedance ({payload.turbidity_ntu:.1f} NTU) at {source.name}",
            message=f"High suspended particulates ({payload.turbidity_ntu:.1f} NTU) impairs disinfection efficiency.",
            remedial_action="Flush sediment from sump and overhead tank. Clean inlet gravel filters. Avoid pump distribution until sediment settles.",
            is_resolved=False,
            created_at=test_now
        )
        db.add(alert)
        alerts_created.append("turbidity_hazard")

    if payload.residual_chlorine_ppm < 0.2 and is_safe:
        alert = WaterQualityAlert(
            gp_id=tenant.gp_id,
            source_id=source.id,
            ftk_test_id=new_test.id,
            alert_type="chlorination_failure",
            severity="warning",
            parameter_name="residual_chlorine_ppm",
            recorded_value=f"{payload.residual_chlorine_ppm:.2f} ppm",
            safe_limit="0.2 - 0.5 ppm",
            title=f"WARNING: Low Residual Chlorine ({payload.residual_chlorine_ppm:.2f} ppm) at {source.name}",
            message=f"Chlorine level is below the minimum prescribed 0.2 ppm at consumer end.",
            remedial_action="Dose chlorinator with fresh bleaching powder (33% available chlorine). Verify at tail-end taps in 2 hours.",
            is_resolved=False,
            created_at=test_now
        )
        db.add(alert)
        alerts_created.append("chlorination_failure")

    # Automatically increment FTK testing count for Indicator 5 if not yet at max (for this GP only)
    ind = db.query(Indicator).filter(Indicator.code == "IND_05").first()
    if ind:
        dp = (
            db.query(IndicatorDataPoint)
            .filter(
                IndicatorDataPoint.indicator_id == ind.id,
                IndicatorDataPoint.gp_id == tenant.gp_id,
            )
            .order_by(IndicatorDataPoint.id.desc())
            .first()
        )
        if dp and dp.numerator_value is not None and dp.denominator_value is not None:
            if dp.numerator_value < dp.denominator_value:
                dp.numerator_value += 1
                recalculate_gp_metrics(db, gp_id=tenant.gp_id)

    log_audit_event(
        db=db,
        action="LOG_FTK_TEST",
        entity_type="FtkTest",
        entity_id=f"Source-{source.id}",
        new_values={
            "source_code": source.source_code,
            "ph": payload.ph,
            "turbidity": payload.turbidity_ntu,
            "chlorine": payload.residual_chlorine_ppm,
            "coliform": coliform,
            "status": chem_status,
            "alerts_created": alerts_created
        },
        performed_by=current_user,
        gp_id=tenant.gp_id,
    )

    db.commit()
    db.refresh(new_test)

    return FtkTestResponse(
        id=new_test.id,
        source_id=new_test.source_id,
        source_name=source.name if source else "Water Source",
        tested_by_id=new_test.tested_by_id,
        tester_name=current_user.full_name,
        test_date=new_test.test_date,
        ph=new_test.ph,
        turbidity_ntu=new_test.turbidity_ntu,
        residual_chlorine_ppm=new_test.residual_chlorine_ppm,
        total_dissolved_solids_ppm=new_test.total_dissolved_solids_ppm,
        coliform_bacteria=new_test.coliform_bacteria,
        coliform_present=new_test.coliform_bacteria,
        chemical_status=new_test.chemical_status,
        overall_status=new_test.chemical_status,
        overall_safe=new_test.overall_safe,
        notes=new_test.notes
    )

# -------------------------------------------------------------------------
# Water Quality Alerts (List & Officer Resolve)
# -------------------------------------------------------------------------
@router.get("/alerts", response_model=List[WaterQualityAlertResponse])
def get_water_quality_alerts(
    is_resolved: Optional[bool] = Query(None),
    source_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """List active or resolved water quality alerts for active GP."""
    query = scoped_query(db, WaterQualityAlert, tenant.gp_id)
    if is_resolved is not None:
        query = query.filter(WaterQualityAlert.is_resolved == is_resolved)
    if source_id is not None:
        query = query.filter(WaterQualityAlert.source_id == source_id)

    alerts = query.order_by(WaterQualityAlert.is_resolved.asc(), WaterQualityAlert.created_at.desc()).all()
    results = []
    for a in alerts:
        src = scoped_query(db, WaterSource, tenant.gp_id).filter(WaterSource.id == a.source_id).first()
        resolver = db.query(User).filter(User.id == a.resolved_by_id).first() if a.resolved_by_id else None
        results.append(WaterQualityAlertResponse(
            id=a.id,
            gp_id=a.gp_id,
            source_id=a.source_id,
            source_code=src.source_code if src else None,
            source_name=src.name if src else None,
            ward_no=src.ward_no if src else None,
            ftk_test_id=a.ftk_test_id,
            alert_type=a.alert_type,
            severity=a.severity,
            parameter_name=a.parameter_name,
            recorded_value=a.recorded_value,
            safe_limit=a.safe_limit,
            title=a.title,
            message=a.message,
            remedial_action=a.remedial_action,
            is_resolved=a.is_resolved,
            resolved_at=a.resolved_at,
            resolved_by_id=a.resolved_by_id,
            resolved_by_name=resolver.full_name if resolver else None,
            resolution_notes=a.resolution_notes,
            created_at=a.created_at
        ))
    return results

@router.post("/alerts/{alert_id}/resolve", response_model=WaterQualityAlertResponse)
def resolve_water_quality_alert(
    alert_id: int,
    payload: WaterQualityAlertResolve,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """
    Panchayat Officer or Admin resolves an unsafe water quality alert after remedial action.
    """
    alert = get_scoped_or_404(db, WaterQualityAlert, alert_id, tenant.gp_id, label="Water quality alert")

    alert.is_resolved = True
    alert.resolved_at = datetime.now(timezone.utc)
    alert.resolved_by_id = current_user.id
    alert.resolution_notes = f"[{payload.action_taken.upper()}] {payload.resolution_notes}"

    # If all alerts for this source are now resolved, restore source status to safe
    remaining_active = (
        scoped_query(db, WaterQualityAlert, tenant.gp_id)
        .filter(
            WaterQualityAlert.source_id == alert.source_id,
            WaterQualityAlert.id != alert.id,
            WaterQualityAlert.is_resolved == False
        )
        .count()
    )
    src = scoped_query(db, WaterSource, tenant.gp_id).filter(WaterSource.id == alert.source_id).first()
    if src and remaining_active == 0:
        src.water_quality_status = "safe"

    log_audit_event(
        db=db,
        action="RESOLVE_WATER_QUALITY_ALERT",
        entity_type="WaterQualityAlert",
        entity_id=str(alert.id),
        new_values={
            "source_id": alert.source_id,
            "alert_type": alert.alert_type,
            "action_taken": payload.action_taken,
            "resolution_notes": alert.resolution_notes
        },
        performed_by=current_user,
        gp_id=tenant.gp_id,
    )

    db.commit()
    db.refresh(alert)

    return WaterQualityAlertResponse(
        id=alert.id,
        gp_id=alert.gp_id,
        source_id=alert.source_id,
        source_code=src.source_code if src else None,
        source_name=src.name if src else None,
        ward_no=src.ward_no if src else None,
        ftk_test_id=alert.ftk_test_id,
        alert_type=alert.alert_type,
        severity=alert.severity,
        parameter_name=alert.parameter_name,
        recorded_value=alert.recorded_value,
        safe_limit=alert.safe_limit,
        title=alert.title,
        message=alert.message,
        remedial_action=alert.remedial_action,
        is_resolved=alert.is_resolved,
        resolved_at=alert.resolved_at,
        resolved_by_id=alert.resolved_by_id,
        resolved_by_name=current_user.full_name,
        resolution_notes=alert.resolution_notes,
        created_at=alert.created_at
    )

# -------------------------------------------------------------------------
# Testing Reminders (Dispatch via WhatsApp/SMS Stub)
# -------------------------------------------------------------------------
@router.get("/reminders", response_model=List[WaterTestingReminderResponse])
def get_testing_reminders(
    source_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """List sent water testing reminders for active GP."""
    query = scoped_query(db, WaterTestingReminder, tenant.gp_id)
    if source_id is not None:
        query = query.filter(WaterTestingReminder.source_id == source_id)

    reminders = query.order_by(WaterTestingReminder.created_at.desc()).limit(50).all()
    results = []
    for r in reminders:
        src = scoped_query(db, WaterSource, tenant.gp_id).filter(WaterSource.id == r.source_id).first()
        results.append(WaterTestingReminderResponse(
            id=r.id,
            gp_id=r.gp_id,
            source_id=r.source_id,
            source_code=src.source_code if src else None,
            source_name=src.name if src else None,
            ward_no=src.ward_no if src else None,
            reminder_type=r.reminder_type,
            recipient_name=r.recipient_name,
            recipient_phone=r.recipient_phone,
            channel=r.channel,
            message=r.message,
            status=r.status,
            due_date=r.due_date,
            created_at=r.created_at
        ))
    return results

@router.post("/reminders/send", response_model=WaterTestingReminderResponse)
def dispatch_testing_reminder(
    payload: WaterTestingReminderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["panchayat_officer", "field_worker", "admin"])),
    tenant: TenantContext = Depends(require_authenticated_tenant),
):
    """
    Dispatch a scheduled or overdue FTK testing reminder to Jal Bandhu / VWSC member via WhatsApp/SMS stub.
    """
    source = get_scoped_or_404(db, WaterSource, payload.source_id, tenant.gp_id, label="Water source")

    due = payload.due_date or (datetime.now(timezone.utc).date() + timedelta(days=2))

    msg = (
        f"🔔 [JalSetu Reminder - {tenant.gp_name}]\n"
        f"Source: {source.name} ({source.source_code}), Ward {source.ward_no}\n"
        f"Action: FTK Water Quality Test is DUE by {due.strftime('%d-%b-%Y')}.\n"
        f"Recipient: {payload.recipient_name}\n"
        f"Please test pH, Residual Chlorine, Turbidity, and Coliform strip. Record via JalSetu app or reply 'TESTED {source.source_code} SAFE'."
    )

    reminder = WaterTestingReminder(
        gp_id=tenant.gp_id,
        source_id=source.id,
        reminder_type=payload.reminder_type or "routine_bi_weekly",
        recipient_name=payload.recipient_name or "Jal Bandhu",
        recipient_phone=payload.recipient_phone or "+919840112233",
        channel=payload.channel or "whatsapp_stub",
        message=msg,
        status="dispatched",
        due_date=due,
        created_at=datetime.now(timezone.utc)
    )
    db.add(reminder)

    log_audit_event(
        db=db,
        action="DISPATCH_TESTING_REMINDER",
        entity_type="WaterTestingReminder",
        entity_id=f"Source-{source.source_code}",
        new_values={
            "source": source.source_code,
            "recipient": payload.recipient_name,
            "channel": payload.channel,
            "due_date": str(due)
        },
        performed_by=current_user,
        gp_id=tenant.gp_id,
    )

    db.commit()
    db.refresh(reminder)

    return WaterTestingReminderResponse(
        id=reminder.id,
        gp_id=reminder.gp_id,
        source_id=reminder.source_id,
        source_code=source.source_code,
        source_name=source.name,
        ward_no=source.ward_no,
        reminder_type=reminder.reminder_type,
        recipient_name=reminder.recipient_name,
        recipient_phone=reminder.recipient_phone,
        channel=reminder.channel,
        message=reminder.message,
        status=reminder.status,
        due_date=reminder.due_date,
        created_at=reminder.created_at
    )

