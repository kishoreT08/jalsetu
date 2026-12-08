"""
Precomputed Multi-Panchayat Roll-Up & Fair Comparison Engine (Phase M2).

Guarantees:
1. All heavy aggregates are stored in precomputed summary tables matching models.py:
   - gp_theme4_summaries
   - hierarchy_rollup_summaries
   - gp_score_snapshots
2. Fair comparison: GPs with zero indicator data points never count as 0,
   never receive a rank (rank = None), and display "No data".
3. Strict scope isolation & zero household/resident PII in all outputs.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.models import (
    Block,
    District,
    GPScoreSnapshot,
    GPTheme4Summary,
    GramPanchayat,
    HierarchyRollupSummary,
    Indicator,
    IndicatorDataPoint,
    State,
)
from app.services.scoring_service import calculate_metric_achievement, compute_composite_pai_score


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _as_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def classify_priority_tier(
    achievement_pct: float,
    target_type: str,
    boolean_value: Optional[bool],
    tier_a_max_exclusive: float = 60.0,
    tier_b_max_exclusive: float = 85.0,
) -> str:
    """
    Maps indicator achievement to configurable Theme 4 Priority Gap Tiers:
    - A: < tier_a_max_exclusive (default 60%) or boolean uncertified
    - B: >= tier_a_max_exclusive and < tier_b_max_exclusive (default 85%)
    - C: >= tier_b_max_exclusive or boolean certified
    """
    if target_type == "boolean":
        return "C" if boolean_value else "A"
    if achievement_pct < tier_a_max_exclusive:
        return "A"
    if achievement_pct < tier_b_max_exclusive:
        return "B"
    return "C"


def _compute_single_gp_summary_payload(
    gp: GramPanchayat,
    blk: Optional[Block],
    dist: Optional[District],
    dps: List[IndicatorDataPoint],
    indicators_by_id: Dict[int, Indicator],
    all_indicators: List[Indicator],
    effective_settings: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    mandatory_codes = set(settings.MANDATORY_INDICATOR_CODES)
    total_indicators = len(all_indicators) or 10
    eff = effective_settings or {}
    gap_tiers = eff.get("gap_tiers") or {}
    tier_a = float(gap_tiers.get("tier_a_max_exclusive", 60.0))
    tier_b = float(gap_tiers.get("tier_b_max_exclusive", 85.0))
    target_overrides = eff.get("indicator_targets") or {}
    weight_overrides = eff.get("indicator_weights") or {}

    dp_by_ind: Dict[int, IndicatorDataPoint] = {}
    for dp in dps:
        existing = dp_by_ind.get(dp.indicator_id)
        if existing is None:
            dp_by_ind[dp.indicator_id] = dp
        else:
            t_new = _as_naive_utc(dp.recorded_at) or datetime.min
            t_old = _as_naive_utc(existing.recorded_at) or datetime.min
            if t_new >= t_old:
                dp_by_ind[dp.indicator_id] = dp

    reported_dps = list(dp_by_ind.values())
    has_data = len(reported_dps) > 0
    indicators_reported = len(reported_dps)
    completeness_pct = round((indicators_reported / total_indicators) * 100.0, 1) if total_indicators > 0 else 0.0
    missing_count = max(0, total_indicators - indicators_reported)

    priority_a = 0
    priority_b = 0
    priority_c = 0
    mandatory_a_codes: List[str] = []
    statuses_map: Dict[str, Dict[str, Any]] = {}
    latest_dt: Optional[datetime] = None

    for ind in all_indicators:
        dp = dp_by_ind.get(ind.id)
        if dp is None:
            statuses_map[ind.code] = {
                "code": ind.code,
                "name": ind.name_en,
                "name_ta": ind.name_ta,
                "name_hi": ind.name_hi,
                "tier": "NO_DATA",
                "pct": None,
                "status": "no_data",
                "mandatory": ind.code in mandatory_codes,
            }
            continue

        _, ach_pct, status_str = calculate_metric_achievement(
            ind,
            dp.numerator_value or 0.0,
            dp.denominator_value or 0.0,
            dp.boolean_value or False,
            target_override=target_overrides.get(ind.code),
        )
        tier = classify_priority_tier(ach_pct, ind.indicator_type, dp.boolean_value, tier_a, tier_b)
        if tier == "A":
            priority_a += 1
            if ind.code in mandatory_codes:
                mandatory_a_codes.append(ind.code)
        elif tier == "B":
            priority_b += 1
        else:
            priority_c += 1

        rec_dt = _as_naive_utc(dp.recorded_at)
        if rec_dt and (latest_dt is None or rec_dt > latest_dt):
            latest_dt = rec_dt

        statuses_map[ind.code] = {
            "code": ind.code,
            "name": ind.name_en,
            "name_ta": ind.name_ta,
            "name_hi": ind.name_hi,
            "tier": tier,
            "pct": round(ach_pct, 1),
            "status": status_str,
            "mandatory": ind.code in mandatory_codes,
        }

    if has_data:
        score_info = compute_composite_pai_score(reported_dps, indicators_by_id, weight_overrides=weight_overrides)
        composite_score: Optional[float] = round(float(score_info["normalized_score"]), 2)
        star_rating: Optional[int] = int(score_info["star_rating"])
        tier_label: str = str(score_info["tier_label"])
    else:
        composite_score = None
        star_rating = None
        tier_label = "No data"

    return {
        "gp_id": gp.id,
        "block_id": gp.block_id,
        "district_id": blk.district_id if blk else None,
        "state_id": dist.state_id if dist else None,
        "lgd_code": gp.lgd_code,
        "gp_code": gp.gp_code,
        "gp_name": gp.name,
        "block_name": gp.block_name or "",
        "district_name": gp.district_name or "",
        "state_name": gp.state_name or "",
        "gp_status": gp.status,
        "has_data": has_data,
        "indicators_reported_count": indicators_reported,
        "data_completeness_pct": completeness_pct,
        "composite_score": composite_score,
        "star_rating": star_rating,
        "tier_label": tier_label,
        "priority_a_count": priority_a,
        "priority_b_count": priority_b,
        "priority_c_count": priority_c,
        "missing_count": missing_count,
        "mandatory_priority_a_flag": len(mandatory_a_codes) > 0,
        "mandatory_priority_a_codes": mandatory_a_codes,
        "indicator_statuses_json": statuses_map,
        "last_updated_at": latest_dt,
    }


def _apply_gp_payload_to_model(row: GPTheme4Summary, payload: Dict[str, Any], now: datetime) -> GPTheme4Summary:
    row.block_id = payload["block_id"]
    row.district_id = payload["district_id"]
    row.state_id = payload["state_id"]
    row.lgd_code = payload["lgd_code"]
    row.gp_code = payload["gp_code"]
    row.gp_name = payload["gp_name"]
    row.block_name = payload["block_name"]
    row.district_name = payload["district_name"]
    row.state_name = payload["state_name"]
    row.gp_status = payload["gp_status"]
    row.has_data = payload["has_data"]
    row.indicators_reported_count = payload["indicators_reported_count"]
    row.data_completeness_pct = payload["data_completeness_pct"]
    row.composite_score = payload["composite_score"]
    row.star_rating = payload["star_rating"]
    row.tier_label = payload["tier_label"]
    row.priority_a_count = payload["priority_a_count"]
    row.priority_b_count = payload["priority_b_count"]
    row.priority_c_count = payload["priority_c_count"]
    row.missing_count = payload["missing_count"]
    row.mandatory_priority_a_flag = payload["mandatory_priority_a_flag"]
    row.mandatory_priority_a_codes = payload["mandatory_priority_a_codes"]
    row.indicator_statuses_json = payload["indicator_statuses_json"]
    row.last_updated_at = payload["last_updated_at"]
    row.computed_at = now
    return row


def _aggregate_hierarchy_stats(
    summaries: List[GPTheme4Summary],
    all_indicators: List[Indicator],
    stale_days: int,
) -> Dict[str, Any]:
    cutoff = _utc_now_naive() - timedelta(days=stale_days)
    mandatory_codes = set(settings.MANDATORY_INDICATOR_CODES)

    total_gps = len(summaries)
    reporting = [s for s in summaries if s.has_data and s.composite_score is not None]
    reporting_gps = len(reporting)
    no_data_gps = total_gps - reporting_gps

    stale_gp_count = sum(
        1 for s in reporting
        if s.last_updated_at is None or _as_naive_utc(s.last_updated_at) < cutoff
    )
    mandatory_a_gp_count = sum(1 for s in reporting if s.mandatory_priority_a_flag)

    avg_score = (
        round(sum(float(s.composite_score) for s in reporting) / reporting_gps, 2)
        if reporting_gps > 0
        else None
    )
    avg_completeness = (
        round(sum(float(s.data_completeness_pct) for s in summaries) / total_gps, 1)
        if total_gps > 0
        else 0.0
    )

    total_a = sum(s.priority_a_count for s in reporting)
    total_b = sum(s.priority_b_count for s in reporting)
    total_c = sum(s.priority_c_count for s in reporting)

    ind_stats: Dict[str, Dict[str, Any]] = {
        ind.code: {
            "code": ind.code,
            "name": ind.name_en,
            "name_ta": ind.name_ta,
            "name_hi": ind.name_hi,
            "mandatory": ind.code in mandatory_codes,
            "reported_count": 0,
            "priority_a_count": 0,
            "priority_b_count": 0,
            "priority_c_count": 0,
            "pct_sum": 0.0,
        }
        for ind in all_indicators
    }

    for s in reporting:
        st_map = s.indicator_statuses_json or {}
        if not isinstance(st_map, dict):
            continue
        for code, entry in st_map.items():
            bucket = ind_stats.get(code)
            if not bucket or not isinstance(entry, dict):
                continue
            tier = entry.get("tier")
            pct = entry.get("pct")
            if tier == "NO_DATA" or pct is None:
                continue
            bucket["reported_count"] += 1
            bucket["pct_sum"] += float(pct)
            if tier == "A":
                bucket["priority_a_count"] += 1
            elif tier == "B":
                bucket["priority_b_count"] += 1
            else:
                bucket["priority_c_count"] += 1

    indicator_averages_list: List[Dict[str, Any]] = []
    indicator_averages_map: Dict[str, Dict[str, Any]] = {}
    for ind in all_indicators:
        b = ind_stats[ind.code]
        rep = b["reported_count"]
        avg_pct = round(b["pct_sum"] / rep, 1) if rep > 0 else None
        item = {
            "code": b["code"],
            "name": b["name"],
            "name_ta": b["name_ta"],
            "name_hi": b["name_hi"],
            "mandatory": b["mandatory"],
            "reported_count": rep,
            "priority_a_count": b["priority_a_count"],
            "priority_b_count": b["priority_b_count"],
            "priority_c_count": b["priority_c_count"],
            "avg_achievement_pct": avg_pct,
        }
        indicator_averages_list.append(item)
        indicator_averages_map[ind.code] = item

    weakest = sorted(
        [row for row in indicator_averages_list if row["reported_count"] > 0],
        key=lambda r: (-r["priority_a_count"], r["avg_achievement_pct"] if r["avg_achievement_pct"] is not None else 999.0),
    )

    return {
        "total_gps": total_gps,
        "reporting_gps": reporting_gps,
        "no_data_gps": no_data_gps,
        "stale_gp_count": stale_gp_count,
        "mandatory_a_gp_count": mandatory_a_gp_count,
        "avg_composite_score": avg_score,
        "avg_completeness_pct": avg_completeness,
        "total_priority_a": total_a,
        "total_priority_b": total_b,
        "total_priority_c": total_c,
        "weakest_indicators": weakest,
        "indicator_averages": indicator_averages_list,
    }


def _apply_hierarchy_agg(
    row: HierarchyRollupSummary,
    scope_name: str,
    parent_name: Optional[str],
    agg: Dict[str, Any],
    now: datetime,
) -> HierarchyRollupSummary:
    row.scope_name = scope_name
    row.parent_name = parent_name
    row.total_gps = agg["total_gps"]
    row.reporting_gps = agg["reporting_gps"]
    row.no_data_gps = agg["no_data_gps"]
    row.avg_composite_score = agg["avg_composite_score"]
    row.avg_completeness_pct = agg["avg_completeness_pct"]
    row.total_priority_a = agg["total_priority_a"]
    row.total_priority_b = agg["total_priority_b"]
    row.total_priority_c = agg["total_priority_c"]
    row.mandatory_a_gp_count = agg["mandatory_a_gp_count"]
    row.stale_gp_count = agg["stale_gp_count"]
    row.weakest_indicators_json = agg["weakest_indicators"]
    row.indicator_averages_json = agg["indicator_averages"]
    row.computed_at = now
    return row


def recompute_hierarchy_summary(
    db: Session,
    scope_level: str,
    scope_id: int,
    stale_days: Optional[int] = None,
) -> Optional[HierarchyRollupSummary]:
    """Recomputes a single hierarchy rollup record from approved GPTheme4Summary rows."""
    eff_stale_days = stale_days or settings.STALE_GP_THRESHOLD_DAYS
    all_indicators = db.query(Indicator).order_by(Indicator.code.asc()).all()
    now = _utc_now_naive()

    q = db.query(GPTheme4Summary).filter(GPTheme4Summary.gp_status == "approved")
    parent_name: Optional[str] = None
    if scope_level == "block":
        blk = db.query(Block).filter(Block.id == scope_id).first()
        if not blk:
            return None
        dist = db.query(District).filter(District.id == blk.district_id).first()
        scope_name = blk.name
        parent_name = dist.name if dist else None
        q = q.filter(GPTheme4Summary.block_id == scope_id)
    elif scope_level == "district":
        dist = db.query(District).filter(District.id == scope_id).first()
        if not dist:
            return None
        st = db.query(State).filter(State.id == dist.state_id).first()
        scope_name = dist.name
        parent_name = st.name if st else None
        q = q.filter(GPTheme4Summary.district_id == scope_id)
    elif scope_level == "state":
        st = db.query(State).filter(State.id == scope_id).first()
        if not st:
            return None
        scope_name = st.name
        parent_name = "India"
        q = q.filter(GPTheme4Summary.state_id == scope_id)
    elif scope_level == "global":
        scope_id = 0
        scope_name = "All States (Platform Overview)"
        parent_name = None
    else:
        return None

    summaries = q.all()
    agg = _aggregate_hierarchy_stats(summaries, all_indicators, eff_stale_days)

    row = (
        db.query(HierarchyRollupSummary)
        .filter(HierarchyRollupSummary.scope_level == scope_level, HierarchyRollupSummary.scope_id == scope_id)
        .first()
    )
    if row is None:
        row = HierarchyRollupSummary(scope_level=scope_level, scope_id=scope_id, scope_name=scope_name)
        db.add(row)
    _apply_hierarchy_agg(row, scope_name, parent_name, agg, now)
    db.commit()
    return row


def refresh_gp_summary_and_ancestors(db: Session, gp_id: int, commit: bool = True) -> Optional[GPTheme4Summary]:
    """Updates GPTheme4Summary + monthly snapshot for one GP and cascades up to Block/District/State/Global."""
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    if not gp:
        return None

    now = _utc_now_naive()
    today_d = now.date()
    period_label = now.strftime("%Y-%m")

    all_indicators = db.query(Indicator).order_by(Indicator.code.asc()).all()
    indicators_by_id = {ind.id: ind for ind in all_indicators}
    blk = db.query(Block).filter(Block.id == gp.block_id).first() if gp.block_id else None
    dist = db.query(District).filter(District.id == blk.district_id).first() if blk else None

    dps = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp.id).all()
    eff_settings = None
    try:
        from app.services.settings_service import resolve_effective_settings
        eff_settings = resolve_effective_settings(db, gp_id=gp.id)["effective"]
    except Exception:
        pass
    payload = _compute_single_gp_summary_payload(gp, blk, dist, dps, indicators_by_id, all_indicators, eff_settings)

    row = db.query(GPTheme4Summary).filter(GPTheme4Summary.gp_id == gp.id).first()
    if row is None:
        row = GPTheme4Summary(gp_id=gp.id)
        db.add(row)
    _apply_gp_payload_to_model(row, payload, now)

    if payload["has_data"] and payload["composite_score"] is not None:
        snap = (
            db.query(GPScoreSnapshot)
            .filter(GPScoreSnapshot.gp_id == gp.id, GPScoreSnapshot.period_label == period_label)
            .first()
        )
        if snap is None:
            snap = GPScoreSnapshot(gp_id=gp.id, period_label=period_label, snapshot_date=today_d)
            db.add(snap)
        snap.block_id = payload["block_id"]
        snap.district_id = payload["district_id"]
        snap.state_id = payload["state_id"]
        snap.snapshot_date = today_d
        snap.has_data = True
        snap.composite_score = payload["composite_score"]
        snap.data_completeness_pct = payload["data_completeness_pct"]
        snap.priority_a_count = payload["priority_a_count"]

    db.flush()

    if payload["block_id"]:
        recompute_hierarchy_summary(db, "block", payload["block_id"])
    if payload["district_id"]:
        recompute_hierarchy_summary(db, "district", payload["district_id"])
    if payload["state_id"]:
        recompute_hierarchy_summary(db, "state", payload["state_id"])
    recompute_hierarchy_summary(db, "global", 0)

    if commit:
        db.commit()
    return row


def refresh_all_rollup_summaries(db: Session, stale_days: Optional[int] = None) -> Dict[str, Any]:
    """
    Fast batch refresh across ALL GPs, Blocks, Districts, States, and Global.
    Uses single grouped bulk loads so 500+ GPs recompute cleanly in <1-2 seconds.
    """
    eff_stale_days = stale_days or settings.STALE_GP_THRESHOLD_DAYS
    now = _utc_now_naive()
    today_d = now.date()
    period_label = now.strftime("%Y-%m")

    all_indicators = db.query(Indicator).order_by(Indicator.code.asc()).all()
    indicators_by_id = {ind.id: ind for ind in all_indicators}

    states = {s.id: s for s in db.query(State).all()}
    districts = {d.id: d for d in db.query(District).all()}
    blocks = {b.id: b for b in db.query(Block).all()}
    gps = db.query(GramPanchayat).all()

    all_dps = db.query(IndicatorDataPoint).all()
    dps_by_gp: Dict[int, List[IndicatorDataPoint]] = defaultdict(list)
    for dp in all_dps:
        dps_by_gp[dp.gp_id].append(dp)

    existing_summaries = {r.gp_id: r for r in db.query(GPTheme4Summary).all()}
    existing_snaps = {
        r.gp_id: r
        for r in db.query(GPScoreSnapshot).filter(GPScoreSnapshot.period_label == period_label).all()
    }

    approved_summaries: List[GPTheme4Summary] = []

    for gp in gps:
        blk = blocks.get(gp.block_id) if gp.block_id else None
        dist = districts.get(blk.district_id) if blk else None
        payload = _compute_single_gp_summary_payload(
            gp, blk, dist, dps_by_gp.get(gp.id, []), indicators_by_id, all_indicators
        )

        row = existing_summaries.get(gp.id)
        if row is None:
            row = GPTheme4Summary(gp_id=gp.id)
            db.add(row)
            existing_summaries[gp.id] = row
        _apply_gp_payload_to_model(row, payload, now)

        if gp.status == "approved":
            approved_summaries.append(row)

        if payload["has_data"] and payload["composite_score"] is not None:
            snap = existing_snaps.get(gp.id)
            if snap is None:
                snap = GPScoreSnapshot(gp_id=gp.id, period_label=period_label, snapshot_date=today_d)
                db.add(snap)
            snap.block_id = payload["block_id"]
            snap.district_id = payload["district_id"]
            snap.state_id = payload["state_id"]
            snap.snapshot_date = today_d
            snap.has_data = True
            snap.composite_score = payload["composite_score"]
            snap.data_completeness_pct = payload["data_completeness_pct"]
            snap.priority_a_count = payload["priority_a_count"]

    by_block: Dict[int, List[GPTheme4Summary]] = defaultdict(list)
    by_district: Dict[int, List[GPTheme4Summary]] = defaultdict(list)
    by_state: Dict[int, List[GPTheme4Summary]] = defaultdict(list)
    for row in approved_summaries:
        if row.block_id:
            by_block[row.block_id].append(row)
        if row.district_id:
            by_district[row.district_id].append(row)
        if row.state_id:
            by_state[row.state_id].append(row)

    existing_hier = {
        (h.scope_level, h.scope_id): h for h in db.query(HierarchyRollupSummary).all()
    }

    def _upsert_h(s_level: str, s_id: int, s_name: str, p_name: Optional[str], items: List[GPTheme4Summary]):
        agg = _aggregate_hierarchy_stats(items, all_indicators, eff_stale_days)
        row = existing_hier.get((s_level, s_id))
        if row is None:
            row = HierarchyRollupSummary(scope_level=s_level, scope_id=s_id, scope_name=s_name)
            db.add(row)
            existing_hier[(s_level, s_id)] = row
        _apply_hierarchy_agg(row, s_name, p_name, agg, now)

    for blk_id, blk in blocks.items():
        dist = districts.get(blk.district_id)
        _upsert_h("block", blk_id, blk.name, dist.name if dist else None, by_block.get(blk_id, []))
    for dist_id, dist in districts.items():
        st = states.get(dist.state_id)
        _upsert_h("district", dist_id, dist.name, st.name if st else None, by_district.get(dist_id, []))
    for st_id, st in states.items():
        _upsert_h("state", st_id, st.name, "India", by_state.get(st_id, []))
    _upsert_h("global", 0, "All States (Platform Overview)", None, approved_summaries)

    db.commit()
    return {
        "gps_refreshed": len(gps),
        "approved_gps": len(approved_summaries),
        "blocks": len(blocks),
        "districts": len(districts),
        "states": len(states),
        "computed_at": now.isoformat(),
    }


def _resolve_validated_target_scope(
    db: Session,
    caller_scope_level: str,
    caller_scope_id: Optional[int],
    target_level: Optional[str],
    target_id: Optional[int],
) -> Tuple[str, int, str, List[Dict[str, Any]]]:
    """
    Validates that any requested drill-down (target_level, target_id) is strictly inside
    the caller's assigned hierarchy scope. Raises 403 on cross-scope probing.
    """
    level_rank = {"block": 1, "district": 2, "state": 3, "global": 4}
    if caller_scope_level not in level_rank:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Multi-panchayat roll-up access requires Block Officer, District Officer, State Admin, or Super Admin role.",
        )

    eff_level = (target_level or caller_scope_level).lower()
    if eff_level not in level_rank:
        raise HTTPException(status_code=400, detail="Invalid target_level. Use block, district, state, or global.")

    if level_rank[eff_level] > level_rank[caller_scope_level]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: cannot view hierarchy level above your assigned scope.",
        )

    eff_id = int(target_id) if target_id is not None else (int(caller_scope_id) if caller_scope_id is not None else 0)
    if eff_level == caller_scope_level:
        expected_id = 0 if caller_scope_level == "global" else int(caller_scope_id or 0)
        if eff_id != expected_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: cross-scope hierarchy access is denied.",
            )

    breadcrumbs: List[Dict[str, Any]] = []
    if eff_level == "global":
        return "global", 0, "All States (Platform Overview)", [{"level": "global", "id": 0, "name": "All States"}]

    if eff_level == "state":
        st = db.query(State).filter(State.id == eff_id).first()
        if not st:
            raise HTTPException(status_code=404, detail="State not found.")
        if caller_scope_level == "state" and st.id != caller_scope_id:
            raise HTTPException(status_code=403, detail="Forbidden: outside assigned state.")
        if caller_scope_level == "global":
            breadcrumbs.append({"level": "global", "id": 0, "name": "All States"})
        breadcrumbs.append({"level": "state", "id": st.id, "name": st.name})
        return "state", st.id, st.name, breadcrumbs

    if eff_level == "district":
        dist = db.query(District).filter(District.id == eff_id).first()
        if not dist:
            raise HTTPException(status_code=404, detail="District not found.")
        st = db.query(State).filter(State.id == dist.state_id).first()
        if caller_scope_level == "district" and dist.id != caller_scope_id:
            raise HTTPException(status_code=403, detail="Forbidden: outside assigned district.")
        if caller_scope_level == "state" and dist.state_id != caller_scope_id:
            raise HTTPException(status_code=403, detail="Forbidden: district does not belong to your state.")
        if caller_scope_level == "global":
            breadcrumbs.append({"level": "global", "id": 0, "name": "All States"})
        if level_rank[caller_scope_level] >= level_rank["state"] and st:
            breadcrumbs.append({"level": "state", "id": st.id, "name": st.name})
        breadcrumbs.append({"level": "district", "id": dist.id, "name": dist.name})
        return "district", dist.id, dist.name, breadcrumbs

    # eff_level == "block"
    blk = db.query(Block).filter(Block.id == eff_id).first()
    if not blk:
        raise HTTPException(status_code=404, detail="Block not found.")
    dist = db.query(District).filter(District.id == blk.district_id).first()
    st = db.query(State).filter(State.id == dist.state_id).first() if dist else None
    if caller_scope_level == "block" and blk.id != caller_scope_id:
        raise HTTPException(status_code=403, detail="Forbidden: outside assigned block.")
    if caller_scope_level == "district" and blk.district_id != caller_scope_id:
        raise HTTPException(status_code=403, detail="Forbidden: block does not belong to your district.")
    if caller_scope_level == "state" and (not dist or dist.state_id != caller_scope_id):
        raise HTTPException(status_code=403, detail="Forbidden: block does not belong to your state.")
    if caller_scope_level == "global":
        breadcrumbs.append({"level": "global", "id": 0, "name": "All States"})
    if level_rank[caller_scope_level] >= level_rank["state"] and st:
        breadcrumbs.append({"level": "state", "id": st.id, "name": st.name})
    if level_rank[caller_scope_level] >= level_rank["district"] and dist:
        breadcrumbs.append({"level": "district", "id": dist.id, "name": dist.name})
    breadcrumbs.append({"level": "block", "id": blk.id, "name": blk.name})
    return "block", blk.id, blk.name, breadcrumbs


def _ensure_summaries_initialized(db: Session) -> None:
    if db.query(GPTheme4Summary.id).first() is None and db.query(GramPanchayat.id).first() is not None:
        refresh_all_rollup_summaries(db)


def query_scoped_rollup_dashboard(
    db: Session,
    caller_scope_level: str,
    caller_scope_id: Optional[int],
    target_level: Optional[str] = None,
    target_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 25,
    search: Optional[str] = None,
    filter_status: str = "all",
    sort_by: str = "score_desc",
    stale_days: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Fast, read-only, strictly scoped roll-up dashboard query backed by precomputed tables.
    Zero personal/household PII returned.
    """
    _ensure_summaries_initialized(db)
    eff_stale_days = stale_days if (stale_days and stale_days > 0) else settings.STALE_GP_THRESHOLD_DAYS
    cutoff_dt = _utc_now_naive() - timedelta(days=eff_stale_days)

    eff_level, eff_id, scope_name, breadcrumbs = _resolve_validated_target_scope(
        db, caller_scope_level, caller_scope_id, target_level, target_id
    )

    hier = (
        db.query(HierarchyRollupSummary)
        .filter(HierarchyRollupSummary.scope_level == eff_level, HierarchyRollupSummary.scope_id == eff_id)
        .first()
    )

    base_scope_q = db.query(GPTheme4Summary).filter(GPTheme4Summary.gp_status == "approved")
    if eff_level == "block":
        base_scope_q = base_scope_q.filter(GPTheme4Summary.block_id == eff_id)
    elif eff_level == "district":
        base_scope_q = base_scope_q.filter(GPTheme4Summary.district_id == eff_id)
    elif eff_level == "state":
        base_scope_q = base_scope_q.filter(GPTheme4Summary.state_id == eff_id)

    dynamic_stale_count = base_scope_q.filter(
        GPTheme4Summary.has_data == True,
        or_(GPTheme4Summary.last_updated_at.is_(None), GPTheme4Summary.last_updated_at < cutoff_dt),
    ).count()

    # Compute true scope ranking ONLY for reporting (has_data=True) GPs using fast tuple scan
    rank_rows = (
        base_scope_q.filter(GPTheme4Summary.has_data == True, GPTheme4Summary.composite_score.isnot(None))
        .with_entities(GPTheme4Summary.gp_id)
        .order_by(
            GPTheme4Summary.composite_score.desc(),
            GPTheme4Summary.data_completeness_pct.desc(),
            GPTheme4Summary.gp_id.asc(),
        )
        .all()
    )
    rank_map = {r[0]: idx + 1 for idx, r in enumerate(rank_rows)}

    filtered_q = base_scope_q
    if search and search.strip():
        pat = f"%{search.strip()}%"
        filtered_q = filtered_q.filter(
            or_(
                GPTheme4Summary.gp_name.ilike(pat),
                GPTheme4Summary.lgd_code.ilike(pat),
                GPTheme4Summary.gp_code.ilike(pat),
                GPTheme4Summary.block_name.ilike(pat),
            )
        )

    if filter_status == "priority_a_mandatory":
        filtered_q = filtered_q.filter(GPTheme4Summary.mandatory_priority_a_flag == True)
    elif filter_status == "stale":
        filtered_q = filtered_q.filter(
            GPTheme4Summary.has_data == True,
            or_(GPTheme4Summary.last_updated_at.is_(None), GPTheme4Summary.last_updated_at < cutoff_dt),
        )
    elif filter_status == "no_data":
        filtered_q = filtered_q.filter(GPTheme4Summary.has_data == False)
    elif filter_status == "reporting":
        filtered_q = filtered_q.filter(GPTheme4Summary.has_data == True)

    total_filtered = filtered_q.count()

    no_data_last = case((GPTheme4Summary.has_data == True, 0), else_=1)
    if sort_by == "score_asc":
        order_clauses = [no_data_last.asc(), GPTheme4Summary.composite_score.asc(), GPTheme4Summary.gp_name.asc()]
    elif sort_by == "completeness_desc":
        order_clauses = [GPTheme4Summary.data_completeness_pct.desc(), GPTheme4Summary.gp_name.asc()]
    elif sort_by == "name_asc":
        order_clauses = [GPTheme4Summary.gp_name.asc()]
    elif sort_by == "priority_a_desc":
        order_clauses = [GPTheme4Summary.priority_a_count.desc(), no_data_last.asc(), GPTheme4Summary.gp_name.asc()]
    else:
        order_clauses = [
            no_data_last.asc(),
            GPTheme4Summary.composite_score.desc(),
            GPTheme4Summary.data_completeness_pct.desc(),
            GPTheme4Summary.gp_name.asc(),
        ]

    safe_page = max(1, page)
    safe_size = min(200, max(1, page_size))
    offset = (safe_page - 1) * safe_size

    paged_rows = filtered_q.order_by(*order_clauses).offset(offset).limit(safe_size).all()

    gp_items: List[Dict[str, Any]] = []
    for summary in paged_rows:
        last_dt = _as_naive_utc(summary.last_updated_at)
        is_stale = bool(summary.has_data and (last_dt is None or last_dt < cutoff_dt))
        mandatory_codes = summary.mandatory_priority_a_codes if isinstance(summary.mandatory_priority_a_codes, list) else []
        statuses = summary.indicator_statuses_json if isinstance(summary.indicator_statuses_json, dict) else {}
        gp_items.append({
            "gp_id": summary.gp_id,
            "lgd_code": summary.lgd_code,
            "gp_code": summary.gp_code,
            "name": summary.gp_name,
            "block_name": summary.block_name,
            "district_name": summary.district_name,
            "state_name": summary.state_name,
            "has_data": bool(summary.has_data),
            "score_display": f"{summary.composite_score:.1f}" if summary.has_data and summary.composite_score is not None else "No data",
            "composite_score": summary.composite_score if summary.has_data else None,
            "rank": rank_map.get(summary.gp_id) if summary.has_data else None,
            "indicators_reported": summary.indicators_reported_count,
            "total_indicators": 10,
            "data_completeness_pct": summary.data_completeness_pct,
            "priority_a_count": summary.priority_a_count,
            "priority_b_count": summary.priority_b_count,
            "priority_c_count": summary.priority_c_count,
            "is_stale": is_stale,
            "mandatory_priority_a_flag": bool(summary.mandatory_priority_a_flag),
            "mandatory_priority_a_codes": mandatory_codes,
            "indicator_statuses": statuses,
            "last_updated_at": last_dt.isoformat() if last_dt else None,
            "public_url": f"/gp/{summary.lgd_code}",
        })

    # Child hierarchy summary units
    child_units: List[Dict[str, Any]] = []
    child_ids_and_level: Optional[Tuple[str, List[int]]] = None
    if eff_level == "global":
        st_ids = [s.id for s in db.query(State.id).order_by(State.name.asc()).all()]
        child_ids_and_level = ("state", st_ids)
    elif eff_level == "state":
        dist_ids = [d.id for d in db.query(District.id).filter(District.state_id == eff_id).order_by(District.name.asc()).all()]
        child_ids_and_level = ("district", dist_ids)
    elif eff_level == "district":
        blk_ids = [b.id for b in db.query(Block.id).filter(Block.district_id == eff_id).order_by(Block.name.asc()).all()]
        child_ids_and_level = ("block", blk_ids)

    if child_ids_and_level and child_ids_and_level[1]:
        c_level, c_ids = child_ids_and_level
        child_rows = (
            db.query(HierarchyRollupSummary)
            .filter(
                HierarchyRollupSummary.scope_level == c_level,
                HierarchyRollupSummary.scope_id.in_(c_ids),
            )
            .order_by(HierarchyRollupSummary.scope_name.asc())
            .all()
        )
        for cu in child_rows:
            child_units.append({
                "scope_level": cu.scope_level,
                "scope_id": cu.scope_id,
                "scope_name": cu.scope_name,
                "total_gps": cu.total_gps,
                "reporting_gps": cu.reporting_gps,
                "no_data_gps": cu.no_data_gps,
                "stale_gps": cu.stale_gp_count,
                "mandatory_alert_gps": cu.mandatory_a_gp_count,
                "avg_composite_score": cu.avg_composite_score,
                "avg_data_completeness_pct": cu.avg_completeness_pct,
                "total_priority_a": cu.total_priority_a,
                "total_priority_b": cu.total_priority_b,
                "total_priority_c": cu.total_priority_c,
            })

    summary_kpis = {
        "scope_level": eff_level,
        "scope_id": eff_id,
        "scope_name": scope_name,
        "total_gps": hier.total_gps if hier else 0,
        "reporting_gps": hier.reporting_gps if hier else 0,
        "no_data_gps": hier.no_data_gps if hier else 0,
        "stale_gps": dynamic_stale_count,
        "stale_threshold_days": eff_stale_days,
        "mandatory_alert_gps": hier.mandatory_a_gp_count if hier else 0,
        "mandatory_indicators": list(settings.MANDATORY_INDICATOR_CODES),
        "avg_composite_score": hier.avg_composite_score if hier else None,
        "avg_data_completeness_pct": hier.avg_completeness_pct if hier else 0.0,
        "total_priority_a": hier.total_priority_a if hier else 0,
        "total_priority_b": hier.total_priority_b if hier else 0,
        "total_priority_c": hier.total_priority_c if hier else 0,
        "computed_at": hier.computed_at.isoformat() if (hier and hier.computed_at) else None,
    }

    weakest = hier.weakest_indicators_json if (hier and isinstance(hier.weakest_indicators_json, list)) else []
    ind_avgs = hier.indicator_averages_json if (hier and isinstance(hier.indicator_averages_json, list)) else []

    return {
        "scope": summary_kpis,
        "breadcrumbs": breadcrumbs,
        "child_units": child_units,
        "weakest_indicators": weakest,
        "indicator_averages": ind_avgs,
        "pagination": {
            "page": safe_page,
            "page_size": safe_size,
            "total_items": total_filtered,
            "total_pages": max(1, (total_filtered + safe_size - 1) // safe_size),
        },
        "gps": gp_items,
    }


def query_scoped_trends(
    db: Session,
    caller_scope_level: str,
    caller_scope_id: Optional[int],
    target_level: Optional[str] = None,
    target_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Returns monthly Theme 4 score trend over time averaged strictly across reporting GPs in scope."""
    _ensure_summaries_initialized(db)
    eff_level, eff_id, scope_name, _ = _resolve_validated_target_scope(
        db, caller_scope_level, caller_scope_id, target_level, target_id
    )

    q = (
        db.query(
            GPScoreSnapshot.period_label,
            func.avg(GPScoreSnapshot.composite_score).label("avg_score"),
            func.avg(GPScoreSnapshot.data_completeness_pct).label("avg_completeness"),
            func.count(GPScoreSnapshot.gp_id).label("reporting_gps"),
            func.sum(GPScoreSnapshot.priority_a_count).label("total_priority_a"),
        )
        .filter(GPScoreSnapshot.has_data == True)
    )
    if eff_level == "block":
        q = q.filter(GPScoreSnapshot.block_id == eff_id)
    elif eff_level == "district":
        q = q.filter(GPScoreSnapshot.district_id == eff_id)
    elif eff_level == "state":
        q = q.filter(GPScoreSnapshot.state_id == eff_id)

    rows = (
        q.group_by(GPScoreSnapshot.period_label)
        .order_by(GPScoreSnapshot.period_label.asc())
        .all()
    )
    return {
        "scope_level": eff_level,
        "scope_id": eff_id,
        "scope_name": scope_name,
        "series": [
            {
                "period_month": r.period_label,
                "avg_composite_score": round(float(r.avg_score), 2) if r.avg_score is not None else None,
                "avg_data_completeness_pct": round(float(r.avg_completeness), 1) if r.avg_completeness is not None else 0.0,
                "reporting_gps": int(r.reporting_gps or 0),
                "total_priority_a": int(r.total_priority_a or 0),
            }
            for r in rows
        ],
    }
