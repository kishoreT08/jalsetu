"""
Safe Read & Propose-Only AI Assistant Tools for JalSetu (Phase 9A).

Security & Privacy Guarantees:
1. All read tools strictly mask personal identifiers: house IDs only, zero resident names,
   zero phone numbers, and zero sensitive credentials are ever returned to the LLM.
2. Write tools are strictly PROPOSE-ONLY. They never mutate domain tables.
   They persist an AIPendingAction record (15-minute expiry) with before/after preview.
3. Role permissions are derived solely from the authenticated server User object.
   Any unauthorized write proposal is refused and permanently logged in audit_log.
"""

import re
import uuid
from datetime import datetime, date, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.sanitization import sanitize_text
from app.core.tenant import resolve_household_in_gp, resolve_user_scope
from app.models.models import (
    Indicator, IndicatorDataPoint, Household, WaterSource, WaterBody,
    WaterLevelLog, Task, Meeting, MeetingDecision, RainfallConfig,
    GramPanchayat, User, UserRole, AIPendingAction
)
from app.services.scoring_service import compute_composite_pai_score, recalculate_gp_metrics
from app.services.audit_service import log_audit_event
from app.services.domain_actions import (
    resolve_indicator, resolve_water_asset, compute_indicator_preview,
    normalize_tap_status, DomainValidationError
)
from app.services.rollup_service import query_scoped_rollup_dashboard

PENDING_EXPIRY_MINUTES = 15

# PII scrubbing defense-in-depth
_FORBIDDEN_PII_KEYS = {"phone", "mobile", "email", "resident_name", "full_name", "password_hash", "reporter_phone", "reporter_name"}
_PHONE_SCRUB_RE = re.compile(r"(?<!\d)(?:\+91[\-\s]?)?[6-9]\d{9}(?!\d)")


def scrub_pii(data: Any) -> Any:
    """Recursively removes PII keys and phone number patterns before sending data to an AI provider."""
    if isinstance(data, dict):
        cleaned = {}
        for k, v in data.items():
            if str(k).lower() in _FORBIDDEN_PII_KEYS:
                continue
            cleaned[k] = scrub_pii(v)
        return cleaned
    if isinstance(data, list):
        return [scrub_pii(item) for item in data]
    if isinstance(data, str):
        return _PHONE_SCRUB_RE.sub("[REDACTED_PHONE]", data)
    return data


def _mask_role_or_label(person_text: Optional[str]) -> str:
    """Returns a non-PII role descriptor rather than a full personal name."""
    if not person_text:
        return "Assigned Staff"
    low = person_text.lower()
    if "officer" in low or "secretary" in low or "bdo" in low:
        return "Panchayat Officer"
    if "vwsc" in low or "samiti" in low or "committee" in low:
        return "VWSC Member"
    if "worker" in low or "engineer" in low or "operator" in low or "jal bandhu" in low:
        return "Field Worker"
    return "Panchayat Staff"


# ---------------------------------------------------------
# Tool Schemas (Anthropic / Provider-Agnostic Tool Spec)
# ---------------------------------------------------------
TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "get_scorecard",
        "description": "Read the overall PAI Theme 4 scorecard, composite score, star rating, and indicator summary for the user's active Gram Panchayat.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_indicator",
        "description": "Read detailed metrics, target benchmark, numerator/denominator or yes/no status, and remarks for one PAI Theme 4 indicator.",
        "input_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Indicator number (1-10) or code (e.g., IND_01, IND_03)."}
            },
            "required": ["id"]
        }
    },
    {
        "name": "list_priority_gaps",
        "description": "List all Priority A (critical), Priority B (improvement), and Priority C (sustenance) indicator gaps.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_households_summary",
        "description": "Read aggregated household tap connection coverage and masked house IDs (never names or phones), optionally filtered by ward number (1-6).",
        "input_schema": {
            "type": "object",
            "properties": {
                "ward": {"type": "integer", "description": "Optional ward number (1 to 6)."}
            },
            "required": []
        }
    },
    {
        "name": "get_water_assets",
        "description": "Read drinking water sources (OHTs, borewells, wells) and traditional water bodies (Eris, ponds, temple tanks) with capacity and desilting status.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_water_levels",
        "description": "Read recorded water level logs for a water asset (e.g. WB-ERI-01 or SRC-OHT-01) within an optional date range.",
        "input_schema": {
            "type": "object",
            "properties": {
                "asset": {"type": "string", "description": "Asset code, numeric ID, or asset name."},
                "start_date": {"type": "string", "description": "Optional start date YYYY-MM-DD."},
                "end_date": {"type": "string", "description": "Optional end date YYYY-MM-DD."}
            },
            "required": ["asset"]
        }
    },
    {
        "name": "get_open_tasks",
        "description": "Read open remedial tasks (assigned, in_progress, submitted_for_review, rejected) with due dates and indicator links.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_gram_sabha_decisions",
        "description": "Read Gram Sabha meeting decisions, resolution statuses, indicator links, and overdue flags.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "get_rainfall_config",
        "description": "Read rainfall baseline configuration, monsoon percentages, runoff coefficient, rooftop RWH parameters, and water budget RWH estimates.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    {
        "name": "propose_update_indicator",
        "description": "PROPOSE ONLY (never writes directly): propose an update to an indicator's numerator/denominator or boolean yes/no value with a note. Requires user confirmation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Indicator number (1-10) or code (e.g. IND_03)."},
                "numerator": {"type": "number", "description": "Numerator value for ratio indicators."},
                "denominator": {"type": "number", "description": "Denominator value for ratio indicators."},
                "boolean_value": {"type": "boolean", "description": "True/False for yes/no indicators (IND_07-IND_10)."},
                "note": {"type": "string", "description": "Reason or field observation note."}
            },
            "required": ["id"]
        }
    },
    {
        "name": "propose_update_household_tap",
        "description": "PROPOSE ONLY: propose updating a household's tap status (functional, non_functional, no_connection) and daily supply hours using masked House ID only.",
        "input_schema": {
            "type": "object",
            "properties": {
                "house_id": {"type": "string", "description": "House ID (e.g. GP-W03-H026)."},
                "status": {"type": "string", "description": "One of: functional, non_functional, no_connection."},
                "supply_hours": {"type": "number", "description": "Daily supply hours (0 to 24)."}
            },
            "required": ["house_id", "status"]
        }
    },
    {
        "name": "propose_record_water_level",
        "description": "PROPOSE ONLY: propose recording a new water level reading for a water source or water body.",
        "input_schema": {
            "type": "object",
            "properties": {
                "asset_id": {"type": "string", "description": "Asset code (e.g. WB-ERI-01, SRC-OHT-01) or ID."},
                "value": {"type": "number", "description": "Water level numeric reading."},
                "date": {"type": "string", "description": "Date in YYYY-MM-DD format (defaults to today)."},
                "unit": {"type": "string", "description": "Unit: meters, feet, or percent."}
            },
            "required": ["asset_id", "value"]
        }
    },
    {
        "name": "propose_create_task",
        "description": "PROPOSE ONLY: propose creating a remedial task linked to an indicator for an Officer or Admin to confirm.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Concise task title."},
                "indicator": {"type": "string", "description": "Indicator code (e.g. IND_03) or number."},
                "assignee_role": {"type": "string", "description": "Role to assign: field_worker, panchayat_officer, or resident."},
                "due_date": {"type": "string", "description": "Due date YYYY-MM-DD."}
            },
            "required": ["title", "indicator", "assignee_role", "due_date"]
        }
    },
    {
        "name": "propose_add_note",
        "description": "PROPOSE ONLY: propose saving a governance or field advisory note attached to an indicator or water asset.",
        "input_schema": {
            "type": "object",
            "properties": {
                "note": {"type": "string", "description": "Observation or recommendation note text."},
                "indicator": {"type": "string", "description": "Optional indicator code (e.g. IND_03)."},
                "asset_id": {"type": "string", "description": "Optional water asset code."}
            },
            "required": ["note"]
        }
    }
]


WRITE_TOOL_NAMES = {
    "propose_update_indicator",
    "propose_update_household_tap",
    "propose_record_water_level",
    "propose_create_task",
    "propose_add_note",
}

OVERSIGHT_ROLES = {
    UserRole.BLOCK_OFFICER.value,
    UserRole.DISTRICT_OFFICER.value,
    UserRole.STATE_ADMIN.value,
}

OVERSIGHT_TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "get_scope_rollup_summary",
        "description": "AGGREGATE-ONLY: Read precomputed Theme 4 roll-up summary across all Gram Panchayats in the user's Block, District, or State scope (zero household PII).",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_scope_gp_ranking",
        "description": "AGGREGATE-ONLY: Read ranked list of Gram Panchayats in the user's administrative scope with scores, completeness, stale (>30d), and mandatory Priority A flags.",
        "input_schema": {
            "type": "object",
            "properties": {
                "filter_status": {"type": "string", "description": "Optional filter: all, priority_a_mandatory, stale, no_data, reporting."}
            },
            "required": [],
        },
    },
    {
        "name": "get_scope_weakest_indicators",
        "description": "AGGREGATE-ONLY: Read the most common weak Theme 4 indicators across Gram Panchayats in the user's Block, District, or State scope.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
]

OVERSIGHT_TOOL_NAMES = {t["name"] for t in OVERSIGHT_TOOL_DEFINITIONS}


def get_allowed_tools_for_role(role: str) -> List[Dict[str, Any]]:
    """Returns tool definitions appropriate for the server-verified user role."""
    if role in OVERSIGHT_ROLES:
        return OVERSIGHT_TOOL_DEFINITIONS
    if role == UserRole.RESIDENT.value:
        return [t for t in TOOL_DEFINITIONS if t["name"] not in WRITE_TOOL_NAMES]
    if role == UserRole.FIELD_WORKER.value:
        return [t for t in TOOL_DEFINITIONS if t["name"] != "propose_create_task"]
    return TOOL_DEFINITIONS


# ---------------------------------------------------------
# Read Tool Implementations (Masked & Aggregated)
# ---------------------------------------------------------
def tool_get_scorecard(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    recalculate_gp_metrics(db, gp_id)
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    data_points = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp_id).all()
    indicators = db.query(Indicator).order_by(Indicator.number).all()
    ind_dict = {i.id: i for i in indicators}
    score = compute_composite_pai_score(data_points, ind_dict)

    items = []
    for dp in data_points:
        ind = ind_dict.get(dp.indicator_id)
        if not ind:
            continue
        items.append({
            "code": ind.code,
            "number": ind.number,
            "name_en": ind.name_en,
            "calculated_percentage": dp.calculated_percentage,
            "target_value": ind.target_value,
            "weighted_score": dp.weighted_score,
            "weight": ind.current_weight,
            "status": dp.status,
        })
    return scrub_pii({
        "gram_panchayat": gp.name if gp else f"Gram Panchayat #{gp_id}",
        "lgd_code": gp.lgd_code if gp else "N/A",
        **score,
        "indicators": sorted(items, key=lambda x: x["number"]),
    })


def tool_get_indicator(db: Session, id: str, gp_id: int = 1) -> Dict[str, Any]:
    ind = resolve_indicator(db, id)
    if not ind:
        return {"error": f"Indicator '{id}' not found."}
    dp = db.query(IndicatorDataPoint).filter(
        IndicatorDataPoint.indicator_id == ind.id,
        IndicatorDataPoint.gp_id == gp_id
    ).first()
    return scrub_pii({
        "code": ind.code,
        "number": ind.number,
        "name_en": ind.name_en,
        "name_ta": ind.name_ta,
        "name_hi": ind.name_hi,
        "indicator_type": ind.indicator_type,
        "unit": ind.unit,
        "target_value": ind.target_value,
        "weight": ind.current_weight,
        "numerator_value": dp.numerator_value if dp else None,
        "denominator_value": dp.denominator_value if dp else None,
        "boolean_value": dp.boolean_value if dp else None,
        "calculated_percentage": dp.calculated_percentage if dp else 0.0,
        "weighted_score": dp.weighted_score if dp else 0.0,
        "status": dp.status if dp else "critical",
        "remarks": dp.remarks if dp else None,
        "benchmark_description": ind.benchmark_description,
    })


def tool_list_priority_gaps(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    recalculate_gp_metrics(db, gp_id)
    data_points = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp_id).all()
    indicators = {i.id: i for i in db.query(Indicator).all()}
    gaps = {"priority_a_critical": [], "priority_b_improvement": [], "priority_c_sustenance": []}

    for dp in data_points:
        ind = indicators.get(dp.indicator_id)
        if not ind:
            continue
        raw_val = dp.calculated_percentage
        ach = 100.0 if (ind.indicator_type == "boolean" and dp.boolean_value) else (
            round(min(100.0, (raw_val / ind.target_value) * 100.0), 2) if ind.target_value > 0 else raw_val
        )
        entry = {
            "code": ind.code,
            "name_en": ind.name_en,
            "achievement_percentage": ach,
            "status": dp.status,
            "remarks": dp.remarks,
        }
        if ach < 60.0:
            gaps["priority_a_critical"].append(entry)
        elif ach < 85.0:
            gaps["priority_b_improvement"].append(entry)
        else:
            gaps["priority_c_sustenance"].append(entry)

    return scrub_pii(gaps)


def tool_get_households_summary(db: Session, ward: Optional[int] = None, gp_id: int = 1) -> Dict[str, Any]:
    query = db.query(Household).filter(Household.gp_id == gp_id)
    if ward is not None:
        query = query.filter(Household.ward_no == int(ward))
    rows = query.order_by(Household.ward_no, Household.house_id).all()

    total = len(rows)
    connected = sum(1 for h in rows if h.has_tap_connection)
    functional = sum(1 for h in rows if h.tap_functional)
    avg_hours = round(sum(h.daily_supply_hours or 0.0 for h in rows) / total, 2) if total else 0.0

    ward_breakdown: Dict[int, Dict[str, Any]] = {}
    for h in rows:
        wb = ward_breakdown.setdefault(h.ward_no, {
            "ward_no": h.ward_no,
            "total_sampled": 0,
            "functional_taps": 0,
            "non_functional_or_pending": 0,
            "house_ids": []
        })
        wb["total_sampled"] += 1
        if h.tap_functional:
            wb["functional_taps"] += 1
        else:
            wb["non_functional_or_pending"] += 1
        wb["house_ids"].append(h.house_id)

    return scrub_pii({
        "privacy_mode": "strict_house_id_only_no_names_or_phones",
        "ward_filter": ward,
        "total_households_sampled": total,
        "connected_count": connected,
        "functional_tap_count": functional,
        "average_daily_supply_hours": avg_hours,
        "wards": list(ward_breakdown.values()),
    })


def tool_get_water_assets(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    sources = db.query(WaterSource).filter(WaterSource.gp_id == gp_id).order_by(WaterSource.ward_no).all()
    bodies = db.query(WaterBody).filter(WaterBody.gp_id == gp_id).order_by(WaterBody.body_code).all()
    return scrub_pii({
        "water_sources": [
            {
                "id": s.id,
                "code": s.source_code,
                "name": s.name,
                "type": s.source_type,
                "ward_no": s.ward_no,
                "capacity_litres": s.capacity_litres,
                "is_functional": s.is_functional,
                "water_quality_status": s.water_quality_status,
            }
            for s in sources
        ],
        "water_bodies": [
            {
                "id": b.id,
                "code": b.body_code,
                "name": b.name,
                "type": b.body_type,
                "area_hectares": b.area_hectares,
                "storage_capacity_mcft": b.storage_capacity_mcft,
                "is_desilted": b.is_desilted,
                "needs_repair": b.needs_repair,
            }
            for b in bodies
        ],
    })


def tool_get_water_levels(
    db: Session,
    asset: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    gp_id: int = 1,
) -> Dict[str, Any]:
    asset_type, resolved = resolve_water_asset(db, asset, gp_id=gp_id)
    if not resolved:
        return {"error": f"Water asset '{asset}' not found."}

    code = resolved.body_code if asset_type == "water_body" else resolved.source_code
    query = db.query(WaterLevelLog).filter(
        WaterLevelLog.gp_id == gp_id,
        WaterLevelLog.asset_code == code,
    )

    if start_date:
        try:
            sd = date.fromisoformat(start_date[:10])
            query = query.filter(WaterLevelLog.recorded_date >= sd)
        except ValueError:
            return {"error": f"Invalid start_date '{start_date}'."}
    if end_date:
        try:
            ed = date.fromisoformat(end_date[:10])
            query = query.filter(WaterLevelLog.recorded_date <= ed)
        except ValueError:
            return {"error": f"Invalid end_date '{end_date}'."}

    logs = query.order_by(WaterLevelLog.recorded_date.desc()).limit(30).all()
    return scrub_pii({
        "asset_code": code,
        "asset_name": resolved.name,
        "asset_type": asset_type,
        "count": len(logs),
        "levels": [
            {
                "id": row.id,
                "level_value": row.level_value,
                "unit": row.unit,
                "recorded_date": row.recorded_date.isoformat(),
                "remarks": row.remarks,
            }
            for row in logs
        ],
    })


def tool_get_open_tasks(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    tasks = (
        db.query(Task)
        .filter(Task.gp_id == gp_id, Task.status != "completed")
        .order_by(Task.due_date.asc())
        .all()
    )
    indicators = {i.id: i for i in db.query(Indicator).all()}
    users = {u.id: u for u in db.query(User).filter(User.gp_id == gp_id).all()}
    today = date.today()

    return scrub_pii({
        "open_count": len(tasks),
        "tasks": [
            {
                "id": t.id,
                "title": t.title,
                "indicator_code": indicators[t.indicator_id].code if t.indicator_id in indicators else None,
                "status": t.status,
                "priority": t.priority,
                "due_date": t.due_date.isoformat() if t.due_date else None,
                "is_overdue": bool(t.due_date and t.due_date < today),
                "assignee_role": users[t.assigned_to_id].role if t.assigned_to_id in users else "field_worker",
            }
            for t in tasks
        ],
    })


def tool_get_gram_sabha_decisions(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    decisions = (
        db.query(MeetingDecision)
        .filter(MeetingDecision.gp_id == gp_id)
        .order_by(MeetingDecision.id.desc())
        .limit(30)
        .all()
    )
    meetings = {m.id: m for m in db.query(Meeting).filter(Meeting.gp_id == gp_id).all()}
    indicators = {i.id: i for i in db.query(Indicator).all()}
    today = date.today()

    return scrub_pii({
        "decisions_count": len(decisions),
        "decisions": [
            {
                "id": d.id,
                "resolution_number": d.resolution_number,
                "meeting_title": meetings[d.meeting_id].title if d.meeting_id in meetings else None,
                "meeting_date": meetings[d.meeting_id].meeting_date.isoformat() if d.meeting_id in meetings and meetings[d.meeting_id].meeting_date else None,
                "indicator_code": indicators[d.indicator_id].code if d.indicator_id in indicators else None,
                "agenda_topic": d.agenda_topic,
                "decision_summary": d.decision_summary,
                "responsible_role": _mask_role_or_label(d.responsible_person),
                "deadline": d.deadline.isoformat() if d.deadline else None,
                "status": d.status,
                "is_overdue": bool(d.deadline and d.status != "done" and d.deadline < today),
            }
            for d in decisions
        ],
    })


def tool_get_rainfall_config(db: Session, gp_id: int = 1) -> Dict[str, Any]:
    cfg = db.query(RainfallConfig).filter(RainfallConfig.gp_id == gp_id).first()
    if not cfg:
        return {"error": "Rainfall configuration has not been recorded yet."}
    harvest_potential_ml = round(
        (cfg.rooftop_catchment_sqm * (cfg.normal_annual_rainfall_mm / 1000.0) * cfg.runoff_coefficient * 1000.0) / 1_000_000.0,
        2
    )
    return scrub_pii({
        "financial_year": cfg.financial_year,
        "normal_annual_rainfall_mm": cfg.normal_annual_rainfall_mm,
        "northeast_monsoon_pct": cfg.northeast_monsoon_pct,
        "southwest_monsoon_pct": cfg.southwest_monsoon_pct,
        "summer_rainfall_pct": cfg.summer_rainfall_pct,
        "runoff_coefficient": cfg.runoff_coefficient,
        "rooftop_catchment_sqm": cfg.rooftop_catchment_sqm,
        "rwh_structures_active": cfg.rwh_structures_active,
        "rwh_structures_target": cfg.rwh_structures_target,
        "estimated_annual_rooftop_rwh_ml": harvest_potential_ml,
        "remarks": cfg.remarks,
    })


# ---------------------------------------------------------
# Propose-Only Write Tool Implementations
# ---------------------------------------------------------
def _check_write_permission(
    db: Session,
    current_user: User,
    tool_name: str,
    original_message: str,
    ip_address: Optional[str] = None,
    gp_id: Optional[int] = None,
) -> Optional[str]:
    """
    Checks server-derived user role. If denied, logs an audit entry and returns refusal message.
    """
    role = current_user.role
    allowed = False
    if role in (UserRole.PANCHAYAT_OFFICER.value, UserRole.ADMIN.value):
        allowed = True
    elif role == UserRole.FIELD_WORKER.value:
        allowed = tool_name in {
            "propose_update_indicator",
            "propose_update_household_tap",
            "propose_record_water_level",
            "propose_add_note",
        }
    else:
        allowed = False

    if not allowed:
        effective_gp = gp_id or getattr(current_user, "gp_id", None) or 1
        log_audit_event(
            db=db,
            action="AI_WRITE_REFUSED",
            entity_type="AIAssistant",
            entity_id=tool_name,
            old_values=None,
            new_values={
                "source": "ai_assistant",
                "user": current_user.username,
                "role": role,
                "tool_name": tool_name,
                "original_message": sanitize_text(original_message[:500]),
                "reason": "Insufficient role permissions for write proposal.",
            },
            performed_by=current_user,
            ip_address=ip_address,
            gp_id=effective_gp,
        )
        return (
            f"Permission denied: Role '{role}' is not authorized to propose '{tool_name}'. "
            "This attempt has been recorded in the governance audit log."
        )
    return None


def _save_pending_action(
    db: Session,
    current_user: User,
    action_type: str,
    tool_name: str,
    payload: Dict[str, Any],
    before_state: Optional[Dict[str, Any]],
    after_state: Dict[str, Any],
    original_message: str,
    validation_warning: Optional[str] = None,
    gp_id: Optional[int] = None,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=PENDING_EXPIRY_MINUTES)
    action_id = str(uuid.uuid4())
    effective_gp = gp_id or getattr(current_user, "gp_id", None) or 1

    record = AIPendingAction(
        id=action_id,
        gp_id=effective_gp,
        user_id=current_user.id,
        user_role=current_user.role,
        action_type=action_type,
        tool_name=tool_name,
        payload=payload,
        before_state=before_state,
        after_state=after_state,
        original_message=sanitize_text(original_message[:1000]),
        status="pending",
        expires_at=expires_at,
        created_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return scrub_pii({
        "proposal_created": True,
        "requires_confirmation": True,
        "action_id": record.id,
        "action_type": action_type,
        "status": "pending",
        "expires_at": expires_at.isoformat(),
        "before": before_state,
        "after": after_state,
        "validation_warning": validation_warning,
        "confirm_endpoint": f"/api/ai/actions/{record.id}/confirm",
        "cancel_endpoint": f"/api/ai/actions/{record.id}/cancel",
    })


# ---------------------------------------------------------
# Aggregate-Only Oversight Roll-Up Tools (No Household PII)
# ---------------------------------------------------------
def tool_get_scope_rollup_summary(db: Session, current_user: User) -> Dict[str, Any]:
    """Returns aggregate Theme 4 summary strictly within the oversight user's server scope."""
    scope = resolve_user_scope(db, current_user)
    dash = query_scoped_rollup_dashboard(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        page=1,
        page_size=25,
    )
    return scrub_pii({
        "privacy_mode": "aggregate_only_zero_household_pii",
        "scope": dash["scope"],
        "child_units": dash["child_units"],
        "weakest_indicators": dash["weakest_indicators"],
        "indicator_averages": dash["indicator_averages"],
    })


def tool_get_scope_gp_ranking(
    db: Session,
    current_user: User,
    filter_status: str = "all",
    limit: int = 20,
) -> Dict[str, Any]:
    """Returns child GP aggregate scores & reporting flags strictly within oversight scope."""
    scope = resolve_user_scope(db, current_user)
    dash = query_scoped_rollup_dashboard(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        page=1,
        page_size=min(max(1, int(limit or 20)), 50),
        filter_status=filter_status or "all",
    )
    return scrub_pii({
        "privacy_mode": "aggregate_only_zero_household_pii",
        "scope": dash["scope"],
        "pagination": dash["pagination"],
        "gps": dash["gps"],
    })


def tool_get_scope_weakest_indicators(db: Session, current_user: User) -> Dict[str, Any]:
    """Returns weakest Theme 4 indicators across the officer's administrative scope."""
    scope = resolve_user_scope(db, current_user)
    dash = query_scoped_rollup_dashboard(
        db=db,
        caller_scope_level=scope["scope_level"],
        caller_scope_id=scope["scope_id"],
        page=1,
        page_size=10,
    )
    return scrub_pii({
        "privacy_mode": "aggregate_only_zero_household_pii",
        "scope_name": dash["scope"].get("scope_name"),
        "scope_level": dash["scope"].get("scope_level"),
        "weakest_indicators": dash["weakest_indicators"],
        "indicator_averages": dash["indicator_averages"],
    })


def execute_ai_tool(
    db: Session,
    tool_name: str,
    tool_args: Dict[str, Any],
    current_user: User,
    original_message: str = "",
    ip_address: Optional[str] = None,
    proposed_actions_collector: Optional[List[Dict[str, Any]]] = None,
    gp_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Executes one read or propose-only AI tool under strict GP/scope isolation, RBAC, and PII scrubbing."""
    args = tool_args or {}
    effective_gp_id = gp_id or getattr(current_user, "gp_id", None) or 1

    # Higher-level oversight roles are strictly restricted to aggregate-only roll-up tools
    if current_user.role in OVERSIGHT_ROLES:
        if tool_name not in OVERSIGHT_TOOL_NAMES:
            log_audit_event(
                db=db,
                action="AI_OVERSIGHT_TOOL_REFUSED",
                entity_type="AIAssistant",
                entity_id=tool_name,
                old_values=None,
                new_values={
                    "source": "ai_assistant",
                    "user": current_user.username,
                    "role": current_user.role,
                    "tool_name": tool_name,
                    "original_message": sanitize_text(original_message[:500]),
                    "reason": "Oversight roles use aggregate-only tools (no household-level or GP mutation tools).",
                },
                performed_by=current_user,
                ip_address=ip_address,
                gp_id=effective_gp_id,
            )
            return {
                "error": (
                    f"Permission denied: Role '{current_user.role}' is restricted to aggregate-only "
                    "block/district/state roll-up tools and cannot access household-level or write tools."
                ),
                "permission_denied": True,
            }
        if tool_name == "get_scope_rollup_summary":
            return tool_get_scope_rollup_summary(db, current_user)
        if tool_name == "get_scope_gp_ranking":
            return tool_get_scope_gp_ranking(db, current_user, filter_status=str(args.get("filter_status") or "all"))
        if tool_name == "get_scope_weakest_indicators":
            return tool_get_scope_weakest_indicators(db, current_user)

    # Read tools (strictly scoped to session gp_id)
    if tool_name == "get_scorecard":
        return tool_get_scorecard(db, gp_id=effective_gp_id)
    if tool_name == "get_indicator":
        return tool_get_indicator(db, str(args.get("id", "")), gp_id=effective_gp_id)
    if tool_name == "list_priority_gaps":
        return tool_list_priority_gaps(db, gp_id=effective_gp_id)
    if tool_name == "get_households_summary":
        return tool_get_households_summary(db, args.get("ward"), gp_id=effective_gp_id)
    if tool_name == "get_water_assets":
        return tool_get_water_assets(db, gp_id=effective_gp_id)
    if tool_name == "get_water_levels":
        return tool_get_water_levels(
            db, str(args.get("asset", "")), args.get("start_date"), args.get("end_date"), gp_id=effective_gp_id
        )
    if tool_name == "get_open_tasks":
        return tool_get_open_tasks(db, gp_id=effective_gp_id)
    if tool_name == "get_gram_sabha_decisions":
        return tool_get_gram_sabha_decisions(db, gp_id=effective_gp_id)
    if tool_name == "get_rainfall_config":
        return tool_get_rainfall_config(db, gp_id=effective_gp_id)

    # Write tools (PROPOSE ONLY)
    if tool_name in WRITE_TOOL_NAMES:
        refusal = _check_write_permission(
            db, current_user, tool_name, original_message, ip_address, gp_id=effective_gp_id
        )
        if refusal:
            return {"error": refusal, "permission_denied": True}

        if tool_name == "propose_update_indicator":
            ind = resolve_indicator(db, args.get("id"))
            if not ind:
                return {"error": f"Indicator '{args.get('id')}' not found."}
            num = args.get("numerator")
            den = args.get("denominator")
            bval = args.get("boolean_value")
            note = sanitize_text(str(args.get("note", "")))
            before, after, warning = compute_indicator_preview(db, ind, num, den, bval, gp_id=effective_gp_id)
            after["remarks"] = note or before.get("remarks")
            proposal = _save_pending_action(
                db=db,
                current_user=current_user,
                action_type="update_indicator",
                tool_name=tool_name,
                payload={
                    "indicator_code": ind.code,
                    "numerator": num,
                    "denominator": den,
                    "boolean_value": bval,
                    "note": note,
                },
                before_state=before,
                after_state=after,
                original_message=original_message,
                validation_warning=warning,
                gp_id=effective_gp_id,
            )
            if proposed_actions_collector is not None:
                proposed_actions_collector.append(proposal)
            return proposal

        if tool_name == "propose_update_household_tap":
            hid = str(args.get("house_id", "")).strip().upper()
            hh = resolve_household_in_gp(db, effective_gp_id, hid)
            if not hh:
                return {"error": f"Household '{hid}' not found in active Gram Panchayat."}
            try:
                has_tap, is_func, canonical = normalize_tap_status(str(args.get("status", "")))
            except DomainValidationError as exc:
                return {"error": str(exc)}
            supply_hrs = args.get("supply_hours")
            before = {
                "house_id": hh.house_id,
                "ward_no": hh.ward_no,
                "has_tap_connection": hh.has_tap_connection,
                "tap_functional": hh.tap_functional,
                "daily_supply_hours": hh.daily_supply_hours,
            }
            after = {
                "house_id": hh.house_id,
                "ward_no": hh.ward_no,
                "status": canonical,
                "has_tap_connection": has_tap,
                "tap_functional": is_func,
                "daily_supply_hours": supply_hrs if supply_hrs is not None else (hh.daily_supply_hours if is_func else 0.0),
            }
            proposal = _save_pending_action(
                db=db,
                current_user=current_user,
                action_type="update_household_tap",
                tool_name=tool_name,
                payload={"house_id": hh.house_id, "status": canonical, "supply_hours": supply_hrs},
                before_state=before,
                after_state=after,
                original_message=original_message,
                gp_id=effective_gp_id,
            )
            if proposed_actions_collector is not None:
                proposed_actions_collector.append(proposal)
            return proposal

        if tool_name == "propose_record_water_level":
            atype, asset = resolve_water_asset(db, args.get("asset_id"), gp_id=effective_gp_id)
            if not asset:
                return {"error": f"Water asset '{args.get('asset_id')}' not found in active Gram Panchayat."}
            code = asset.body_code if atype == "water_body" else asset.source_code
            latest = db.query(WaterLevelLog).filter(
                WaterLevelLog.gp_id == effective_gp_id,
                WaterLevelLog.asset_code == code,
            ).order_by(
                WaterLevelLog.recorded_date.desc()
            ).first()
            before = {
                "asset_code": code,
                "asset_name": asset.name,
                "latest_level_value": latest.level_value if latest else None,
                "unit": latest.unit if latest else "meters",
                "recorded_date": latest.recorded_date.isoformat() if latest else None,
            }
            val = args.get("value")
            dt_str = str(args.get("date") or date.today().isoformat())[:10]
            unit = str(args.get("unit") or "meters")
            after = {
                "asset_code": code,
                "asset_name": asset.name,
                "level_value": val,
                "unit": unit,
                "recorded_date": dt_str,
            }
            proposal = _save_pending_action(
                db=db,
                current_user=current_user,
                action_type="record_water_level",
                tool_name=tool_name,
                payload={"asset_id": code, "value": val, "date": dt_str, "unit": unit},
                before_state=before,
                after_state=after,
                original_message=original_message,
                gp_id=effective_gp_id,
            )
            if proposed_actions_collector is not None:
                proposed_actions_collector.append(proposal)
            return proposal

        if tool_name == "propose_create_task":
            ind = resolve_indicator(db, args.get("indicator"))
            if not ind:
                return {"error": f"Indicator '{args.get('indicator')}' not found."}
            title = sanitize_text(str(args.get("title", "")))
            role = str(args.get("assignee_role", "field_worker")).strip().lower()
            due = str(args.get("due_date") or (date.today() + timedelta(days=7)).isoformat())[:10]
            before = None
            after = {
                "title": title,
                "indicator_code": ind.code,
                "assignee_role": role,
                "due_date": due,
                "status": "assigned",
            }
            proposal = _save_pending_action(
                db=db,
                current_user=current_user,
                action_type="create_task",
                tool_name=tool_name,
                payload={"title": title, "indicator": ind.code, "assignee_role": role, "due_date": due},
                before_state=before,
                after_state=after,
                original_message=original_message,
                gp_id=effective_gp_id,
            )
            if proposed_actions_collector is not None:
                proposed_actions_collector.append(proposal)
            return proposal

        if tool_name == "propose_add_note":
            note_txt = sanitize_text(str(args.get("note", "")))
            ind_ref = args.get("indicator")
            asset_ref = args.get("asset_id")
            before = None
            after = {
                "note_text": note_txt,
                "indicator_code": str(ind_ref) if ind_ref else None,
                "asset_code": str(asset_ref) if asset_ref else None,
            }
            proposal = _save_pending_action(
                db=db,
                current_user=current_user,
                action_type="add_note",
                tool_name=tool_name,
                payload={"note": note_txt, "indicator": ind_ref, "asset_id": asset_ref},
                before_state=before,
                after_state=after,
                original_message=original_message,
                gp_id=effective_gp_id,
            )
            if proposed_actions_collector is not None:
                proposed_actions_collector.append(proposal)
            return proposal

    return {"error": f"Unknown tool '{tool_name}'."}
