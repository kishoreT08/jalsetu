"""
Shared Validated Domain Action Services for JalSetu.

Both standard REST UI endpoints (e.g. /api/v1/indicators) and the Phase 9A
AI Assistant confirmation pipeline execute mutations exclusively through these
functions, ensuring identical validation, score recalculation, audit logging,
and transactional rollback guarantees.
"""

from datetime import datetime, date, timedelta, timezone
from typing import Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from app.core.sanitization import sanitize_text
from app.models.models import (
    Indicator, IndicatorDataPoint, IndicatorStatusLog, Household,
    WaterSource, WaterBody, WaterLevelLog, Task, TaskNotification,
    AssistantNote, AIPendingAction, User, UserRole
)
from app.services.scoring_service import calculate_metric_achievement
from app.services.audit_service import log_audit_event


class DomainValidationError(ValueError):
    """Raised when domain validation fails (maps cleanly to HTTP 400)."""


def resolve_indicator(db: Session, indicator_ref: Any) -> Optional[Indicator]:
    """Resolves an indicator by numeric ID, number, or code (e.g. 1, '1', 'IND_01')."""
    if indicator_ref is None:
        return None
    ref_str = str(indicator_ref).strip().upper()
    if ref_str.isdigit():
        num = int(ref_str)
        ind = db.query(Indicator).filter((Indicator.id == num) | (Indicator.number == num)).first()
        if ind:
            return ind
    if ref_str.startswith("IND_"):
        suffix = ref_str.replace("IND_", "")
        if suffix.isdigit():
            normalized_code = f"IND_{int(suffix):02d}"
            ind = db.query(Indicator).filter(Indicator.code == normalized_code).first()
            if ind:
                return ind
    return db.query(Indicator).filter(Indicator.code == ref_str).first()


def resolve_water_asset(db: Session, asset_ref: Any, gp_id: Optional[int] = None) -> Tuple[Optional[str], Optional[Any]]:
    """
    Resolves a WaterSource or WaterBody by ID, prefixed ID (e.g. 'WB-ERI-01', 'SRC-OHT-01'),
    or partial case-insensitive name match, strictly scoped to gp_id when provided.
    """
    if asset_ref is None:
        return None, None
    ref = str(asset_ref).strip()

    def _q(model):
        q = db.query(model)
        if gp_id is not None:
            q = q.filter(model.gp_id == int(gp_id))
        return q

    body = _q(WaterBody).filter(WaterBody.body_code.ilike(ref)).first()
    if body:
        return "water_body", body
    source = _q(WaterSource).filter(WaterSource.source_code.ilike(ref)).first()
    if source:
        return "water_source", source

    if ref.isdigit():
        num = int(ref)
        if num >= 1000:
            body = _q(WaterBody).filter(WaterBody.id == (num - 1000)).first()
            if body:
                return "water_body", body
        source = _q(WaterSource).filter(WaterSource.id == num).first()
        if source:
            return "water_source", source
        body = _q(WaterBody).filter(WaterBody.id == num).first()
        if body:
            return "water_body", body

    body = _q(WaterBody).filter(WaterBody.name.ilike(f"%{ref}%")).first()
    if body:
        return "water_body", body
    source = _q(WaterSource).filter(WaterSource.name.ilike(f"%{ref}%")).first()
    if source:
        return "water_source", source
    return None, None


def validate_indicator_update_values(
    indicator: Indicator,
    numerator: Optional[float],
    denominator: Optional[float],
    boolean_value: Optional[bool]
) -> None:
    """Enforces mathematical and domain bounds on indicator data entries."""
    if indicator.indicator_type == "boolean":
        if boolean_value is None:
            raise DomainValidationError(
                f"Indicator {indicator.code} ({indicator.name_en}) requires a boolean true/false value."
            )
        return

    # Ratio indicator validation
    if numerator is None or denominator is None:
        raise DomainValidationError(
            f"Indicator {indicator.code} ({indicator.name_en}) requires both numerator and denominator."
        )
    if numerator < 0:
        raise DomainValidationError("Numerator value cannot be negative.")
    if denominator <= 0:
        raise DomainValidationError("Denominator value must be greater than zero.")
    if numerator > denominator:
        raise DomainValidationError(
            f"Invalid ratio: numerator ({numerator}) cannot exceed denominator ({denominator})."
        )


def compute_indicator_preview(
    db: Session,
    indicator: Indicator,
    numerator: Optional[float],
    denominator: Optional[float],
    boolean_value: Optional[bool],
    gp_id: int = 1
) -> Tuple[Dict[str, Any], Dict[str, Any], Optional[str]]:
    """Computes before/after preview without mutating DB; returns (before, after, validation_warning)."""
    dp = db.query(IndicatorDataPoint).filter(
        IndicatorDataPoint.indicator_id == indicator.id,
        IndicatorDataPoint.gp_id == gp_id
    ).first()

    before = {
        "indicator_code": indicator.code,
        "indicator_name": indicator.name_en,
        "numerator_value": dp.numerator_value if dp else None,
        "denominator_value": dp.denominator_value if dp else None,
        "boolean_value": dp.boolean_value if dp else None,
        "calculated_percentage": dp.calculated_percentage if dp else 0.0,
        "weighted_score": dp.weighted_score if dp else 0.0,
        "status": dp.status if dp else "critical",
        "remarks": dp.remarks if dp else None,
    }

    eff_num = numerator if numerator is not None else (dp.numerator_value if dp else None)
    eff_den = denominator if denominator is not None else (dp.denominator_value if dp else None)
    eff_bool = boolean_value if boolean_value is not None else (dp.boolean_value if dp else None)

    warning = None
    try:
        validate_indicator_update_values(indicator, eff_num, eff_den, eff_bool)
        raw_val, ach_pct, status_val = calculate_metric_achievement(
            indicator, eff_num or 0.0, eff_den or 0.0, bool(eff_bool)
        )
        weighted = round((ach_pct / 100.0) * indicator.current_weight, 2)
    except DomainValidationError as exc:
        warning = str(exc)
        raw_val = round(((eff_num or 0.0) / eff_den) * 100.0, 2) if (eff_den and eff_den > 0) else 0.0
        weighted = before["weighted_score"]
        status_val = "invalid"

    after = {
        "indicator_code": indicator.code,
        "indicator_name": indicator.name_en,
        "numerator_value": eff_num,
        "denominator_value": eff_den,
        "boolean_value": eff_bool,
        "calculated_percentage": raw_val,
        "weighted_score": weighted,
        "status": status_val,
    }
    return before, after, warning


def apply_indicator_update(
    db: Session,
    current_user: User,
    indicator_ref: Any,
    numerator_value: Optional[float] = None,
    denominator_value: Optional[float] = None,
    boolean_value: Optional[bool] = None,
    remarks: Optional[str] = None,
    gp_id: int = 1,
    metric_id: Optional[int] = None,
    audit_source: str = "ui",
    original_message: Optional[str] = None,
    action_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Shared validated service to update an indicator metric.
    Used by both UI endpoints and AI assistant confirmation.
    """
    dp = None
    if metric_id is not None:
        dp = db.query(IndicatorDataPoint).filter(
            IndicatorDataPoint.id == metric_id,
            IndicatorDataPoint.gp_id == gp_id
        ).first()
        if not dp:
            raise DomainValidationError(f"Indicator data point {metric_id} not found.")
        indicator = db.query(Indicator).filter(Indicator.id == dp.indicator_id).first()
    else:
        indicator = resolve_indicator(db, indicator_ref)
        if not indicator:
            raise DomainValidationError(f"Indicator '{indicator_ref}' not found.")
        dp = db.query(IndicatorDataPoint).filter(
            IndicatorDataPoint.indicator_id == indicator.id,
            IndicatorDataPoint.gp_id == gp_id
        ).first()
        if not dp:
            dp = IndicatorDataPoint(
                indicator_id=indicator.id,
                gp_id=gp_id,
                recorded_by_id=current_user.id
            )
            db.add(dp)
            db.flush()

    if not indicator:
        raise DomainValidationError("Indicator definition not found.")

    eff_num = numerator_value if numerator_value is not None else dp.numerator_value
    eff_den = denominator_value if denominator_value is not None else dp.denominator_value
    eff_bool = boolean_value if boolean_value is not None else dp.boolean_value

    # Authoritative shared domain validation
    validate_indicator_update_values(indicator, eff_num, eff_den, eff_bool)

    before_state = {
        "numerator_value": dp.numerator_value,
        "denominator_value": dp.denominator_value,
        "boolean_value": dp.boolean_value,
        "calculated_percentage": dp.calculated_percentage,
        "weighted_score": dp.weighted_score,
        "status": dp.status,
        "remarks": dp.remarks,
        "recorded_by_id": dp.recorded_by_id,
    }

    clean_remarks = sanitize_text(remarks) if remarks is not None else dp.remarks

    dp.numerator_value = eff_num
    dp.denominator_value = eff_den
    dp.boolean_value = eff_bool
    if remarks is not None:
        dp.remarks = clean_remarks

    raw_val, ach_pct, status_val = calculate_metric_achievement(
        indicator,
        dp.numerator_value or 0.0,
        dp.denominator_value or 0.0,
        dp.boolean_value or False
    )
    dp.calculated_percentage = raw_val
    dp.weighted_score = round((ach_pct / 100.0) * indicator.current_weight, 2)
    old_status = dp.status
    dp.status = status_val
    dp.recorded_by_id = current_user.id
    dp.recorded_at = datetime.now(timezone.utc)

    status_log = IndicatorStatusLog(
        indicator_id=indicator.id,
        gp_id=dp.gp_id,
        changed_by_id=current_user.id,
        old_status=old_status,
        new_status=status_val,
        old_score=before_state["weighted_score"],
        new_score=dp.weighted_score,
        reason=clean_remarks or f"Updated by {current_user.role} via {audit_source}"
    )
    db.add(status_log)

    after_state = {
        "source": audit_source,
        "user": current_user.username,
        "original_message": original_message,
        "action_id": action_id,
        "indicator_code": indicator.code,
        "numerator_value": dp.numerator_value,
        "denominator_value": dp.denominator_value,
        "boolean_value": dp.boolean_value,
        "calculated_percentage": dp.calculated_percentage,
        "weighted_score": dp.weighted_score,
        "status": dp.status,
        "remarks": dp.remarks,
    }

    audit_entry = log_audit_event(
        db=db,
        gp_id=dp.gp_id,
        action="AI_UPDATE_INDICATOR" if audit_source == "ai_assistant" else "UPDATE_METRIC",
        entity_type="IndicatorDataPoint",
        entity_id=str(dp.id),
        old_values={"source": audit_source, **before_state},
        new_values=after_state,
        performed_by=current_user,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(dp)
    try:
        from app.services.rollup_service import refresh_gp_summary_and_ancestors
        refresh_gp_summary_and_ancestors(db, dp.gp_id)
    except Exception:
        pass

    return {
        "dp": dp,
        "indicator": indicator,
        "achievement_percentage": ach_pct,
        "before_state": before_state,
        "after_state": after_state,
        "audit_log_id": audit_entry.id,
    }


def normalize_tap_status(status_str: str) -> Tuple[bool, bool, str]:
    """Maps human/AI status string to (has_tap_connection, tap_functional, canonical_label)."""
    s = (status_str or "").strip().lower()
    if s in ("functional", "working", "active", "yes", "ok"):
        return True, True, "functional"
    if s in ("non_functional", "defective", "broken", "inactive", "not_working"):
        return True, False, "non_functional"
    if s in ("no_connection", "unconnected", "pending", "none", "no"):
        return False, False, "no_connection"
    raise DomainValidationError(
        "Invalid household tap status. Must be 'functional', 'non_functional', or 'no_connection'."
    )


def apply_household_tap_update(
    db: Session,
    current_user: User,
    house_id: str,
    status_str: str,
    supply_hours: Optional[float] = None,
    gp_id: Optional[int] = None,
    audit_source: str = "ai_assistant",
    original_message: Optional[str] = None,
    action_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Shared validated service to update a household's tap status and daily supply hours (tenant-scoped)."""
    target_gp = gp_id or current_user.gp_id or 1
    clean_hid = (house_id or "").strip().upper()
    hh = db.query(Household).filter(
        Household.gp_id == int(target_gp),
        (Household.house_id == clean_hid) | (Household.legacy_house_id == clean_hid)
    ).first()
    if not hh:
        raise DomainValidationError(f"Household '{clean_hid}' not found in active Gram Panchayat.")

    has_tap, is_func, canonical = normalize_tap_status(status_str)
    if supply_hours is not None:
        if supply_hours < 0 or supply_hours > 24:
            raise DomainValidationError("Daily supply_hours must be between 0 and 24 hours.")

    before_state = {
        "house_id": hh.house_id,
        "has_tap_connection": hh.has_tap_connection,
        "tap_functional": hh.tap_functional,
        "daily_supply_hours": hh.daily_supply_hours,
    }

    hh.has_tap_connection = has_tap
    hh.tap_functional = is_func
    if supply_hours is not None:
        hh.daily_supply_hours = round(float(supply_hours), 2)
    elif not is_func:
        hh.daily_supply_hours = 0.0

    after_state = {
        "source": audit_source,
        "user": current_user.username,
        "original_message": original_message,
        "action_id": action_id,
        "house_id": hh.house_id,
        "status": canonical,
        "has_tap_connection": hh.has_tap_connection,
        "tap_functional": hh.tap_functional,
        "daily_supply_hours": hh.daily_supply_hours,
    }

    audit_entry = log_audit_event(
        db=db,
        gp_id=hh.gp_id,
        action="AI_UPDATE_HOUSEHOLD_TAP" if audit_source == "ai_assistant" else "UPDATE_HOUSEHOLD_TAP",
        entity_type="Household",
        entity_id=hh.house_id,
        old_values={"source": audit_source, **before_state},
        new_values=after_state,
        performed_by=current_user,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(hh)
    return {
        "household": hh,
        "before_state": before_state,
        "after_state": after_state,
        "audit_log_id": audit_entry.id,
    }


def apply_water_level_record(
    db: Session,
    current_user: User,
    asset_ref: Any,
    value: float,
    date_str: Optional[str] = None,
    unit: str = "meters",
    remarks: Optional[str] = None,
    gp_id: Optional[int] = None,
    audit_source: str = "ai_assistant",
    original_message: Optional[str] = None,
    action_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Shared validated service to log a water level reading for a source or water body."""
    target_gp = gp_id or current_user.gp_id or 1
    asset_type, asset = resolve_water_asset(db, asset_ref, gp_id=int(target_gp))
    if not asset:
        raise DomainValidationError(f"Water asset '{asset_ref}' not found in active Gram Panchayat.")

    if value is None or value < 0 or value > 500:
        raise DomainValidationError("Water level value must be between 0 and 500.")

    if date_str:
        try:
            rec_date = date.fromisoformat(date_str.strip()[:10])
        except ValueError:
            raise DomainValidationError(f"Invalid date format '{date_str}'. Expected YYYY-MM-DD.")
    else:
        rec_date = date.today()

    if rec_date > date.today() + timedelta(days=1):
        raise DomainValidationError("Recorded water level date cannot be in the future.")

    clean_unit = (unit or "meters").strip().lower()
    if clean_unit not in ("meters", "feet", "percent", "mcft"):
        clean_unit = "meters"

    code = asset.body_code if asset_type == "water_body" else asset.source_code
    clean_remarks = sanitize_text(remarks) if remarks else f"Recorded via {audit_source}"

    row = WaterLevelLog(
        gp_id=asset.gp_id,
        asset_type=asset_type,
        asset_id=asset.id,
        asset_code=code,
        asset_name=asset.name,
        level_value=round(float(value), 2),
        unit=clean_unit,
        recorded_date=rec_date,
        recorded_by_id=current_user.id,
        remarks=clean_remarks,
    )
    db.add(row)
    db.flush()

    after_state = {
        "source": audit_source,
        "user": current_user.username,
        "original_message": original_message,
        "action_id": action_id,
        "water_level_log_id": row.id,
        "asset_code": code,
        "asset_name": asset.name,
        "level_value": row.level_value,
        "unit": clean_unit,
        "recorded_date": rec_date.isoformat(),
    }

    audit_entry = log_audit_event(
        db=db,
        gp_id=asset.gp_id,
        action="AI_RECORD_WATER_LEVEL" if audit_source == "ai_assistant" else "RECORD_WATER_LEVEL",
        entity_type="WaterLevelLog",
        entity_id=str(row.id),
        old_values=None,
        new_values=after_state,
        performed_by=current_user,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(row)
    return {
        "water_level_log": row,
        "before_state": None,
        "after_state": after_state,
        "audit_log_id": audit_entry.id,
    }


def apply_create_task(
    db: Session,
    current_user: User,
    title: str,
    indicator_ref: Any,
    assignee_role: str = "field_worker",
    due_date_str: Optional[str] = None,
    priority: str = "medium",
    description: Optional[str] = None,
    gp_id: Optional[int] = None,
    audit_source: str = "ai_assistant",
    original_message: Optional[str] = None,
    action_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Shared validated service to create a remedial task (tenant-scoped)."""
    target_gp = gp_id or current_user.gp_id or 1
    clean_title = sanitize_text(title)
    if len(clean_title) < 3 or len(clean_title) > 200:
        raise DomainValidationError("Task title must be between 3 and 200 characters.")

    ind = resolve_indicator(db, indicator_ref)
    if not ind:
        raise DomainValidationError(f"Indicator '{indicator_ref}' not found.")

    norm_role = (assignee_role or "field_worker").strip().lower()
    if norm_role not in (UserRole.FIELD_WORKER.value, UserRole.PANCHAYAT_OFFICER.value, UserRole.RESIDENT.value):
        raise DomainValidationError(f"Invalid assignee_role '{assignee_role}'.")

    assignee = db.query(User).filter(
        User.gp_id == int(target_gp),
        User.role == norm_role,
        User.is_active == True
    ).first()
    if not assignee:
        assignee = current_user

    if due_date_str:
        try:
            due_dt = date.fromisoformat(due_date_str.strip()[:10])
        except ValueError:
            raise DomainValidationError(f"Invalid due_date '{due_date_str}'. Expected YYYY-MM-DD.")
    else:
        due_dt = date.today() + timedelta(days=7)

    clean_priority = (priority or "medium").strip().lower()
    if clean_priority not in ("low", "medium", "high", "urgent"):
        clean_priority = "medium"

    clean_desc = sanitize_text(description) if description else f"Created via {audit_source} for {ind.code}."

    new_task = Task(
        gp_id=int(target_gp),
        indicator_id=ind.id,
        assigned_to_id=assignee.id,
        created_by_id=current_user.id,
        title=clean_title,
        description=clean_desc,
        due_date=due_dt,
        priority=clean_priority,
        status="assigned",
    )
    db.add(new_task)
    db.flush()

    notif = TaskNotification(
        gp_id=int(target_gp),
        task_id=new_task.id,
        recipient_id=assignee.id,
        notification_type="task_assigned",
        title=f"New Task Assigned: {new_task.title}",
        message=f"Assigned for {ind.code} ({ind.name_en}). Deadline: {due_dt.isoformat()}.",
        is_read=False,
    )
    db.add(notif)

    after_state = {
        "source": audit_source,
        "user": current_user.username,
        "original_message": original_message,
        "action_id": action_id,
        "task_id": new_task.id,
        "title": new_task.title,
        "indicator_code": ind.code,
        "assignee_role": assignee.role,
        "due_date": due_dt.isoformat(),
        "status": "assigned",
    }

    audit_entry = log_audit_event(
        db=db,
        gp_id=int(target_gp),
        action="AI_CREATE_TASK" if audit_source == "ai_assistant" else "CREATE_TASK",
        entity_type="Task",
        entity_id=str(new_task.id),
        old_values=None,
        new_values=after_state,
        performed_by=current_user,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(new_task)
    return {
        "task": new_task,
        "before_state": None,
        "after_state": after_state,
        "audit_log_id": audit_entry.id,
    }


def apply_add_note(
    db: Session,
    current_user: User,
    note_text: str,
    indicator_ref: Optional[Any] = None,
    asset_ref: Optional[Any] = None,
    gp_id: Optional[int] = None,
    audit_source: str = "ai_assistant",
    original_message: Optional[str] = None,
    action_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Shared validated service to attach a governance or field observation note (tenant-scoped)."""
    target_gp = gp_id or current_user.gp_id or 1
    clean_note = sanitize_text(note_text)
    if len(clean_note) < 3 or len(clean_note) > 2000:
        raise DomainValidationError("Note text must be between 3 and 2000 characters.")

    ind_code = None
    if indicator_ref:
        ind = resolve_indicator(db, indicator_ref)
        if not ind:
            raise DomainValidationError(f"Indicator '{indicator_ref}' not found.")
        ind_code = ind.code

    asset_code = None
    if asset_ref:
        atype, asset = resolve_water_asset(db, asset_ref, gp_id=int(target_gp))
        if not asset:
            raise DomainValidationError(f"Water asset '{asset_ref}' not found in active Gram Panchayat.")
        asset_code = asset.body_code if atype == "water_body" else asset.source_code

    note_row = AssistantNote(
        gp_id=int(target_gp),
        indicator_code=ind_code,
        asset_code=asset_code,
        note_text=clean_note,
        source=audit_source,
        created_by_id=current_user.id,
    )
    db.add(note_row)
    db.flush()

    after_state = {
        "source": audit_source,
        "user": current_user.username,
        "original_message": original_message,
        "action_id": action_id,
        "note_id": note_row.id,
        "indicator_code": ind_code,
        "asset_code": asset_code,
        "note_text": clean_note,
    }

    audit_entry = log_audit_event(
        db=db,
        gp_id=int(target_gp),
        action="AI_ADD_NOTE" if audit_source == "ai_assistant" else "ADD_NOTE",
        entity_type="AssistantNote",
        entity_id=str(note_row.id),
        old_values=None,
        new_values=after_state,
        performed_by=current_user,
        ip_address=ip_address,
    )

    db.commit()
    db.refresh(note_row)
    return {
        "note": note_row,
        "before_state": None,
        "after_state": after_state,
        "audit_log_id": audit_entry.id,
    }


def undo_ai_action(
    db: Session,
    pending_action: AIPendingAction,
    current_user: User,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Reverts a confirmed AI assistant action within the 10-minute undo window."""
    if pending_action.status != "confirmed":
        raise DomainValidationError(f"Cannot undo action in status '{pending_action.status}'.")

    now = datetime.now(timezone.utc)
    undo_exp = pending_action.undo_expires_at
    if undo_exp and undo_exp.tzinfo is None:
        undo_exp = undo_exp.replace(tzinfo=timezone.utc)
    if not undo_exp or now > undo_exp:
        raise DomainValidationError("Undo window (10 minutes) has expired for this action.")

    atype = pending_action.action_type
    before = pending_action.before_state or {}
    entity_id = pending_action.applied_entity_id

    if atype == "update_indicator":
        dp = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.id == int(entity_id)).first()
        if not dp:
            raise DomainValidationError("Target IndicatorDataPoint no longer exists.")
        ind = db.query(Indicator).filter(Indicator.id == dp.indicator_id).first()
        old_status = dp.status
        old_score = dp.weighted_score
        dp.numerator_value = before.get("numerator_value")
        dp.denominator_value = before.get("denominator_value")
        dp.boolean_value = before.get("boolean_value")
        dp.calculated_percentage = before.get("calculated_percentage", 0.0)
        dp.weighted_score = before.get("weighted_score", 0.0)
        dp.status = before.get("status", "needs_improvement")
        dp.remarks = before.get("remarks")
        dp.recorded_by_id = before.get("recorded_by_id")
        dp.recorded_at = now
        db.add(IndicatorStatusLog(
            indicator_id=ind.id if ind else dp.indicator_id,
            gp_id=dp.gp_id,
            changed_by_id=current_user.id,
            old_status=old_status,
            new_status=dp.status,
            old_score=old_score,
            new_score=dp.weighted_score,
            reason=f"Undo of AI action {pending_action.id}",
        ))
    elif atype == "update_household_tap":
        hh = db.query(Household).filter(
            Household.gp_id == pending_action.gp_id,
            Household.house_id == entity_id
        ).first()
        if not hh:
            raise DomainValidationError("Target Household no longer exists.")
        hh.has_tap_connection = before.get("has_tap_connection", True)
        hh.tap_functional = before.get("tap_functional", True)
        hh.daily_supply_hours = before.get("daily_supply_hours", 0.0)
    elif atype == "record_water_level":
        db.query(WaterLevelLog).filter(WaterLevelLog.id == int(entity_id), WaterLevelLog.gp_id == pending_action.gp_id).delete()
    elif atype == "create_task":
        tid = int(entity_id)
        db.query(TaskNotification).filter(TaskNotification.task_id == tid, TaskNotification.gp_id == pending_action.gp_id).delete()
        db.query(Task).filter(Task.id == tid, Task.gp_id == pending_action.gp_id).delete()
    elif atype == "add_note":
        db.query(AssistantNote).filter(AssistantNote.id == int(entity_id), AssistantNote.gp_id == pending_action.gp_id).delete()
    else:
        raise DomainValidationError(f"Unsupported action_type '{atype}' for undo.")

    pending_action.status = "undone"
    pending_action.undone_at = now

    audit_entry = log_audit_event(
        db=db,
        gp_id=pending_action.gp_id,
        action="AI_ACTION_UNDONE",
        entity_type=pending_action.applied_entity_type or atype,
        entity_id=str(entity_id),
        old_values=pending_action.after_state,
        new_values={
            "source": "ai_assistant",
            "user": current_user.username,
            "undone_action_id": pending_action.id,
            "restored_state": before,
        },
        performed_by=current_user,
        ip_address=ip_address,
    )
    db.commit()
    return {
        "action_id": pending_action.id,
        "status": "undone",
        "restored_state": before,
        "audit_log_id": audit_entry.id,
    }
