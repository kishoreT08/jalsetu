"""
Hierarchical Versioned Settings & Data-Driven Indicator Loader (Phase M4).

Hierarchy resolution order (lowest -> highest precedence):
  global (scope_level='global', scope_id=0)
    -> state (scope_level='state', scope_id=State.id)
      -> gp (scope_level='gp', scope_id=GramPanchayat.id)

Every change creates an immutable ScopedSettingVersion row with effective_from
timestamp and writes an entry to AuditLog.
"""

from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import canonicalize_role
from app.core.tenant import resolve_user_scope
from app.models.models import (
    Block,
    District,
    GramPanchayat,
    Indicator,
    ScopedSettingVersion,
    State,
    TranslationOverride,
    User,
    UserRole,
    WaterTariffConfig,
)
from app.services.audit_service import log_audit_event

INDICATORS_JSON_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "pai_theme4_indicators.json")
)
PAI_MAPPING_JSON_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "data", "pai_export_mapping.json")
)


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def load_indicator_definitions_json(path: str = INDICATORS_JSON_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_pai_export_mapping_json(path: str = PAI_MAPPING_JSON_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def sync_indicators_from_json(db: Session, catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Loads/syncs the 10 Theme 4 indicators directly from JSON definition file."""
    data = catalog or load_indicator_definitions_json()
    items = data.get("indicators") or []
    if not items:
        raise HTTPException(status_code=400, detail="Indicator catalog JSON must contain a non-empty 'indicators' array.")

    inserted = 0
    updated = 0
    existing = {ind.code: ind for ind in db.query(Indicator).all()}
    for item in items:
        code = str(item.get("code") or "").strip().upper()
        if not code:
            continue
        ind = existing.get(code)
        if ind is None:
            ind = Indicator(
                code=code,
                number=int(item["number"]),
                name_en=item["name_en"],
                name_ta=item.get("name_ta") or item["name_en"],
                name_hi=item.get("name_hi") or item["name_en"],
                category=item.get("category") or "Theme 4",
                indicator_type=item.get("indicator_type") or "ratio",
                unit=item.get("unit") or "%",
                target_value=float(item.get("target_value", 100.0)),
                default_weight=float(item.get("default_weight", 10.0)),
                current_weight=float(item.get("default_weight", 10.0)),
                numerator_description=item.get("numerator_description"),
                denominator_description=item.get("denominator_description"),
                yes_no_criteria=item.get("yes_no_criteria"),
                benchmark_description=item.get("benchmark_description"),
            )
            db.add(ind)
            existing[code] = ind
            inserted += 1
        else:
            ind.number = int(item["number"])
            ind.name_en = item["name_en"]
            ind.name_ta = item.get("name_ta") or item["name_en"]
            ind.name_hi = item.get("name_hi") or item["name_en"]
            ind.category = item.get("category") or ind.category
            ind.indicator_type = item.get("indicator_type") or ind.indicator_type
            ind.unit = item.get("unit") or ind.unit
            ind.target_value = float(item.get("target_value", ind.target_value))
            ind.default_weight = float(item.get("default_weight", ind.default_weight))
            ind.numerator_description = item.get("numerator_description")
            ind.denominator_description = item.get("denominator_description")
            ind.yes_no_criteria = item.get("yes_no_criteria")
            ind.benchmark_description = item.get("benchmark_description")
            updated += 1

    db.commit()
    return {
        "schema_version": data.get("schema_version"),
        "pai_version": data.get("pai_version"),
        "weight_verification_notice": data.get("weight_verification_notice"),
        "inserted": inserted,
        "updated": updated,
        "total": len(items),
    }


def get_default_global_settings(db: Optional[Session] = None) -> Dict[str, Any]:
    """Neutral multi-state baseline defaults loaded from JSON (no hardcoded state-specific rules)."""
    catalog = load_indicator_definitions_json()
    ind_weights: Dict[str, float] = {}
    ind_targets: Dict[str, float] = {}
    ind_defs: Dict[str, Dict[str, Any]] = {}

    for item in catalog.get("indicators", []):
        code = item["code"]
        ind_weights[code] = float(item.get("default_weight", 10.0))
        ind_targets[code] = float(item.get("target_value", 100.0))
        ind_defs[code] = {
            "name_en": item["name_en"],
            "name_ta": item.get("name_ta", item["name_en"]),
            "name_hi": item.get("name_hi", item["name_en"]),
            "indicator_type": item.get("indicator_type", "ratio"),
            "numerator_description": item.get("numerator_description"),
            "denominator_description": item.get("denominator_description"),
            "yes_no_criteria": item.get("yes_no_criteria"),
        }

    # Preserve DB Indicator.current_weight if adjusted globally before scoped settings exist
    if db is not None:
        for ind in db.query(Indicator).all():
            ind_weights[ind.code] = float(ind.current_weight)
            ind_targets[ind.code] = float(ind.target_value)

    mapping = load_pai_export_mapping_json()

    return {
        "default_language": "en",
        "enabled_languages": ["en", "ta", "hi"],
        "financial_year": "2024-2025",
        "lpcd_norm": 55.0,
        "rainfall_default_mm": 1100.0,
        "house_id_format": "{GPCODE}-W{WARD:02d}-H{SEQ:03d}",
        "gap_tiers": {
            "tier_a_max_exclusive": 60.0,
            "tier_b_max_exclusive": 85.0,
        },
        "water_tariff": {
            "monthly_domestic": 60.0,
            "monthly_commercial": 150.0,
            "annual_supply_cost": 450000.0,
            "due_days": 15,
        },
        "indicator_weights": ind_weights,
        "indicator_targets": ind_targets,
        "indicator_definitions": ind_defs,
        "weight_verification_notice": catalog.get(
            "weight_verification_notice",
            "To be verified against the official PAI portal.",
        ),
        "pai_export_mapping": mapping,
    }


def _deep_merge_with_provenance(
    base: Dict[str, Any],
    override: Dict[str, Any],
    provenance: Dict[str, str],
    source_tag: str,
) -> Dict[str, Any]:
    out = deepcopy(base)
    for k, v in (override or {}).items():
        if v is None:
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            sub_out = deepcopy(out[k])
            for sk, sv in v.items():
                if sv is None:
                    continue
                if isinstance(sv, dict) and isinstance(sub_out.get(sk), dict):
                    sub_out[sk] = {**sub_out[sk], **sv}
                else:
                    sub_out[sk] = deepcopy(sv)
                provenance[f"{k}.{sk}"] = source_tag
            out[k] = sub_out
        else:
            out[k] = deepcopy(v)
            provenance[k] = source_tag
    return out


def _resolve_state_id_for_gp(db: Session, gp_id: int) -> Optional[int]:
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == int(gp_id)).first()
    if not gp or not gp.block_id:
        return None
    blk = db.query(Block).filter(Block.id == gp.block_id).first()
    if not blk or not blk.district_id:
        return None
    dist = db.query(District).filter(District.id == blk.district_id).first()
    return int(dist.state_id) if dist else None


def _get_latest_effective_row(
    db: Session,
    scope_level: str,
    scope_id: int,
    as_of: Optional[datetime] = None,
) -> Optional[ScopedSettingVersion]:
    cutoff = as_of or _utc_now_naive()
    return (
        db.query(ScopedSettingVersion)
        .filter(
            ScopedSettingVersion.scope_level == scope_level,
            ScopedSettingVersion.scope_id == int(scope_id),
            ScopedSettingVersion.effective_from <= cutoff,
            ScopedSettingVersion.is_active == True,
        )
        .order_by(ScopedSettingVersion.version.desc())
        .first()
    )


def resolve_effective_settings(
    db: Session,
    gp_id: Optional[int] = None,
    state_id: Optional[int] = None,
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Resolves Global -> State -> GP effective settings with per-field provenance."""
    defaults = get_default_global_settings(db)
    provenance: Dict[str, str] = {}
    for k, v in defaults.items():
        provenance[k] = "default"
        if isinstance(v, dict):
            for sk in v.keys():
                provenance[f"{k}.{sk}"] = "default"

    eff_state_id = int(state_id) if state_id else (_resolve_state_id_for_gp(db, gp_id) if gp_id else None)

    effective = deepcopy(defaults)
    versions_info: Dict[str, Any] = {"global": None, "state": None, "gp": None}

    global_row = _get_latest_effective_row(db, "global", 0, as_of)
    if global_row:
        effective = _deep_merge_with_provenance(effective, global_row.settings_json, provenance, "global")
        versions_info["global"] = {
            "version": global_row.version,
            "effective_from": global_row.effective_from.isoformat(),
            "change_reason": global_row.change_reason,
        }

    if eff_state_id:
        state_row = _get_latest_effective_row(db, "state", eff_state_id, as_of)
        if state_row:
            effective = _deep_merge_with_provenance(effective, state_row.settings_json, provenance, "state")
            versions_info["state"] = {
                "scope_id": eff_state_id,
                "version": state_row.version,
                "effective_from": state_row.effective_from.isoformat(),
                "change_reason": state_row.change_reason,
            }

    if gp_id:
        gp_row = _get_latest_effective_row(db, "gp", int(gp_id), as_of)
        if gp_row:
            effective = _deep_merge_with_provenance(effective, gp_row.settings_json, provenance, "gp")
            versions_info["gp"] = {
                "scope_id": int(gp_id),
                "version": gp_row.version,
                "effective_from": gp_row.effective_from.isoformat(),
                "change_reason": gp_row.change_reason,
            }

        # Sync GP's active WaterTariffConfig & RainfallConfig display hint if present and not overridden at GP settings
        if provenance.get("water_tariff.monthly_domestic") == "default":
            tariff = (
                db.query(WaterTariffConfig)
                .filter(WaterTariffConfig.gp_id == int(gp_id), WaterTariffConfig.is_active == True)
                .first()
            )
            if tariff:
                effective["water_tariff"] = {
                    "monthly_domestic": float(tariff.monthly_rate),
                    "monthly_commercial": float(tariff.commercial_rate),
                    "annual_supply_cost": float(tariff.annual_supply_cost),
                    "due_days": int(tariff.due_days),
                }

    return {
        "gp_id": gp_id,
        "state_id": eff_state_id,
        "effective": effective,
        "provenance": provenance,
        "versions": versions_info,
    }


def _validate_settings_patch(patch: Dict[str, Any]) -> None:
    if not isinstance(patch, dict) or not patch:
        raise HTTPException(status_code=400, detail="Settings update payload cannot be empty.")

    if "lpcd_norm" in patch and patch["lpcd_norm"] is not None:
        val = float(patch["lpcd_norm"])
        if val <= 0 or val > 500:
            raise HTTPException(status_code=400, detail="lpcd_norm must be between 1 and 500 litres/person/day.")

    if "rainfall_default_mm" in patch and patch["rainfall_default_mm"] is not None:
        val = float(patch["rainfall_default_mm"])
        if val <= 0 or val > 15000:
            raise HTTPException(status_code=400, detail="rainfall_default_mm must be between 1 and 15000 mm.")

    if "house_id_format" in patch and patch["house_id_format"]:
        fmt = str(patch["house_id_format"])
        if "{WARD" not in fmt or "{SEQ" not in fmt:
            raise HTTPException(status_code=400, detail="house_id_format must include {WARD...} and {SEQ...} tokens.")

    if "gap_tiers" in patch and isinstance(patch["gap_tiers"], dict):
        ta = patch["gap_tiers"].get("tier_a_max_exclusive")
        tb = patch["gap_tiers"].get("tier_b_max_exclusive")
        if ta is not None and tb is not None:
            if not (0 < float(ta) < float(tb) <= 100.0):
                raise HTTPException(
                    status_code=400,
                    detail="Gap tiers must satisfy 0 < tier_a_max_exclusive < tier_b_max_exclusive <= 100.",
                )

    if "water_tariff" in patch and isinstance(patch["water_tariff"], dict):
        for k in ("monthly_domestic", "monthly_commercial", "annual_supply_cost"):
            if patch["water_tariff"].get(k) is not None and float(patch["water_tariff"][k]) < 0:
                raise HTTPException(status_code=400, detail=f"water_tariff.{k} cannot be negative.")
        if patch["water_tariff"].get("due_days") is not None and not (1 <= int(patch["water_tariff"]["due_days"]) <= 60):
            raise HTTPException(status_code=400, detail="water_tariff.due_days must be between 1 and 60.")

    if "indicator_weights" in patch and isinstance(patch["indicator_weights"], dict):
        for code, w in patch["indicator_weights"].items():
            if w is not None and (float(w) < 0 or float(w) > 100):
                raise HTTPException(status_code=400, detail=f"Weight for {code} must be between 0 and 100.")

    if "indicator_targets" in patch and isinstance(patch["indicator_targets"], dict):
        for code, tval in patch["indicator_targets"].items():
            if tval is not None and (float(tval) <= 0 or float(tval) > 100):
                raise HTTPException(status_code=400, detail=f"Target for {code} must be > 0 and <= 100.")


def _assert_caller_can_edit_scope(db: Session, caller: User, scope_level: str, scope_id: int) -> None:
    canon = canonicalize_role((caller.role or "").lower())
    user_scope = resolve_user_scope(db, caller)

    if scope_level == "global":
        if canon != UserRole.ADMIN.value:
            raise HTTPException(status_code=403, detail="Only System Admin / Super Admin can update global settings.")
        return

    if scope_level == "state":
        if not db.query(State).filter(State.id == scope_id).first():
            raise HTTPException(status_code=404, detail="State not found.")
        if canon == UserRole.ADMIN.value:
            return
        if caller.role == UserRole.STATE_ADMIN.value and user_scope["scope_id"] == scope_id:
            return
        raise HTTPException(status_code=403, detail="Forbidden: cannot modify settings for another state.")

    if scope_level == "gp":
        if not db.query(GramPanchayat).filter(GramPanchayat.id == scope_id).first():
            raise HTTPException(status_code=404, detail="Gram Panchayat not found.")
        if canon == UserRole.ADMIN.value:
            return
        if canon == UserRole.PANCHAYAT_OFFICER.value and caller.gp_id == scope_id:
            return
        raise HTTPException(status_code=403, detail="Forbidden: cannot modify settings outside your active Gram Panchayat.")

    raise HTTPException(status_code=400, detail="scope_level must be 'global', 'state', or 'gp'.")


def update_scoped_settings(
    db: Session,
    caller: User,
    scope_level: str,
    scope_id: int,
    patch: Dict[str, Any],
    change_reason: str = "Updated settings via Admin console",
    effective_from: Optional[datetime] = None,
) -> Dict[str, Any]:
    s_level = scope_level.lower().strip()
    s_id = 0 if s_level == "global" else int(scope_id)

    _assert_caller_can_edit_scope(db, caller, s_level, s_id)
    _validate_settings_patch(patch)

    prev = (
        db.query(ScopedSettingVersion)
        .filter(ScopedSettingVersion.scope_level == s_level, ScopedSettingVersion.scope_id == s_id)
        .order_by(ScopedSettingVersion.version.desc())
        .first()
    )
    prev_json = deepcopy(prev.settings_json) if prev and isinstance(prev.settings_json, dict) else {}
    new_json = _deep_merge_with_provenance(prev_json, patch, {}, s_level)
    next_ver = (prev.version + 1) if prev else 1

    # Deactivate prior version rows for this scope if effective immediately
    eff_dt = (effective_from.astimezone(timezone.utc).replace(tzinfo=None) if (effective_from and effective_from.tzinfo) else effective_from) or _utc_now_naive()
    for old_active in (
        db.query(ScopedSettingVersion)
        .filter(
            ScopedSettingVersion.scope_level == s_level,
            ScopedSettingVersion.scope_id == s_id,
            ScopedSettingVersion.is_active == True,
        )
        .all()
    ):
        old_active.is_active = False

    row = ScopedSettingVersion(
        scope_level=s_level,
        scope_id=s_id,
        version=next_ver,
        effective_from=eff_dt,
        settings_json=new_json,
        change_reason=change_reason.strip() if change_reason else "Settings update",
        updated_by_id=caller.id,
        is_active=True,
    )
    db.add(row)
    db.flush()

    # Keep GP's WaterTariffConfig in sync ONLY for that GP when GP tariff changes
    if s_level == "gp" and "water_tariff" in patch and isinstance(patch["water_tariff"], dict):
        wt = (
            db.query(WaterTariffConfig)
            .filter(WaterTariffConfig.gp_id == s_id, WaterTariffConfig.is_active == True)
            .first()
        )
        wt_patch = patch["water_tariff"]
        if wt:
            if wt_patch.get("monthly_domestic") is not None:
                wt.monthly_rate = float(wt_patch["monthly_domestic"])
            if wt_patch.get("monthly_commercial") is not None:
                wt.commercial_rate = float(wt_patch["monthly_commercial"])
            if wt_patch.get("annual_supply_cost") is not None:
                wt.annual_supply_cost = float(wt_patch["annual_supply_cost"])
            if wt_patch.get("due_days") is not None:
                wt.due_days = int(wt_patch["due_days"])
        else:
            db.add(WaterTariffConfig(
                gp_id=s_id,
                tariff_name="GP Configured Water Tariff",
                monthly_rate=float(wt_patch.get("monthly_domestic", 60.0)),
                commercial_rate=float(wt_patch.get("monthly_commercial", 150.0)),
                annual_supply_cost=float(wt_patch.get("annual_supply_cost", 450000.0)),
                due_days=int(wt_patch.get("due_days", 15)),
                is_active=True,
            ))

    audit_gp_id = s_id if s_level == "gp" else (caller.gp_id or 1)
    log_audit_event(
        db=db,
        gp_id=audit_gp_id,
        action="UPDATE_SCOPED_SETTINGS",
        entity_type="ScopedSettingVersion",
        entity_id=f"{s_level}:{s_id}:v{next_ver}",
        old_values=prev_json or None,
        new_values={"version": next_ver, "scope_level": s_level, "scope_id": s_id, "reason": change_reason, "patch": patch},
        performed_by=caller,
    )
    db.commit()
    db.refresh(row)

    # Recalculate scores & rollups strictly for affected GP or hierarchy without touching unrelated GPs
    try:
        from app.services.scoring_service import recalculate_gp_metrics
        from app.services.rollup_service import refresh_gp_summary_and_ancestors, refresh_all_rollup_summaries
        if s_level == "gp":
            recalculate_gp_metrics(db, s_id)
            refresh_gp_summary_and_ancestors(db, s_id)
        else:
            for g in db.query(GramPanchayat).all():
                recalculate_gp_metrics(db, g.id)
            refresh_all_rollup_summaries(db)
    except Exception:
        pass

    return {
        "id": row.id,
        "scope_level": row.scope_level,
        "scope_id": row.scope_id,
        "version": row.version,
        "effective_from": row.effective_from.isoformat(),
        "change_reason": row.change_reason,
        "settings": row.settings_json,
    }


def list_settings_history(db: Session, scope_level: str, scope_id: int) -> List[Dict[str, Any]]:
    s_level = scope_level.lower().strip()
    s_id = 0 if s_level == "global" else int(scope_id)
    rows = (
        db.query(ScopedSettingVersion)
        .filter(ScopedSettingVersion.scope_level == s_level, ScopedSettingVersion.scope_id == s_id)
        .order_by(ScopedSettingVersion.version.desc())
        .all()
    )
    users = {u.id: u.username for u in db.query(User).all()}
    return [
        {
            "id": r.id,
            "scope_level": r.scope_level,
            "scope_id": r.scope_id,
            "version": r.version,
            "effective_from": r.effective_from.isoformat() if r.effective_from else None,
            "change_reason": r.change_reason,
            "updated_by": users.get(r.updated_by_id, "system"),
            "is_active": r.is_active,
            "settings": r.settings_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


# ==================== TRANSLATION OVERRIDES ====================


def list_translation_overrides(
    db: Session,
    language_code: Optional[str] = None,
    gp_id: Optional[int] = None,
    state_id: Optional[int] = None,
) -> Dict[str, Any]:
    q = db.query(TranslationOverride)
    if language_code:
        q = q.filter(TranslationOverride.language_code == language_code.strip().lower())
    rows = q.order_by(TranslationOverride.language_code.asc(), TranslationOverride.translation_key.asc()).all()

    eff_state_id = state_id or (_resolve_state_id_for_gp(db, gp_id) if gp_id else None)
    # Build merged overrides map (global -> state -> gp) per language
    merged: Dict[str, Dict[str, Any]] = {}
    precedence_order = [("global", 0)]
    if eff_state_id:
        precedence_order.append(("state", eff_state_id))
    if gp_id:
        precedence_order.append(("gp", int(gp_id)))

    for lvl, sid in precedence_order:
        for r in rows:
            if r.scope_level == lvl and int(r.scope_id) == sid:
                merged.setdefault(r.language_code, {})[r.translation_key] = r.translated_text

    return {
        "merged_by_language": merged,
        "items": [
            {
                "id": r.id,
                "language_code": r.language_code,
                "scope_level": r.scope_level,
                "scope_id": r.scope_id,
                "translation_key": r.translation_key,
                "translated_text": r.translated_text,
                "is_machine_generated": r.is_machine_generated,
                "needs_review": r.needs_review,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ],
    }


def upsert_translation_override(
    db: Session,
    caller: User,
    language_code: str,
    scope_level: str,
    scope_id: int,
    translation_key: str,
    translated_text: str,
    is_machine_generated: bool = False,
) -> Dict[str, Any]:
    s_level = scope_level.lower().strip()
    s_id = 0 if s_level == "global" else int(scope_id)
    _assert_caller_can_edit_scope(db, caller, s_level, s_id)

    lang = language_code.strip().lower()
    tkey = translation_key.strip()
    if not lang or not tkey or not translated_text.strip():
        raise HTTPException(status_code=400, detail="language_code, translation_key, and translated_text are required.")

    row = (
        db.query(TranslationOverride)
        .filter(
            TranslationOverride.language_code == lang,
            TranslationOverride.scope_level == s_level,
            TranslationOverride.scope_id == s_id,
            TranslationOverride.translation_key == tkey,
        )
        .first()
    )
    if row is None:
        row = TranslationOverride(
            language_code=lang,
            scope_level=s_level,
            scope_id=s_id,
            translation_key=tkey,
            translated_text=translated_text.strip(),
            is_machine_generated=bool(is_machine_generated),
            needs_review=bool(is_machine_generated),
            updated_by_id=caller.id,
        )
        db.add(row)
    else:
        row.translated_text = translated_text.strip()
        row.is_machine_generated = bool(is_machine_generated)
        row.needs_review = bool(is_machine_generated)
        row.updated_by_id = caller.id

    db.flush()
    log_audit_event(
        db=db,
        gp_id=s_id if s_level == "gp" else (caller.gp_id or 1),
        action="UPSERT_TRANSLATION_OVERRIDE",
        entity_type="TranslationOverride",
        entity_id=f"{lang}:{tkey}",
        new_values={
            "language_code": lang,
            "scope_level": s_level,
            "scope_id": s_id,
            "translation_key": tkey,
            "is_machine_generated": is_machine_generated,
        },
        performed_by=caller,
    )
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "language_code": row.language_code,
        "scope_level": row.scope_level,
        "scope_id": row.scope_id,
        "translation_key": row.translation_key,
        "translated_text": row.translated_text,
        "is_machine_generated": row.is_machine_generated,
        "needs_review": row.needs_review,
    }
