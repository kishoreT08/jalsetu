from typing import List, Dict, Any, Tuple, Optional
from sqlalchemy.orm import Session
from app.models.models import Indicator, IndicatorDataPoint, GramPanchayat

def calculate_metric_achievement(
    indicator: Indicator,
    numerator: float,
    denominator: float,
    boolean_value: bool,
    target_override: Optional[float] = None,
) -> Tuple[float, float, str]:
    """
    Computes (raw_value, achievement_percentage, status) for an indicator.
    Targets come from data/scoped settings (target_override -> indicator.target_value), never hardcoded state constants.
    """
    raw_val = 0.0
    achievement_pct = 0.0
    status = "needs_improvement"

    if indicator.indicator_type == "boolean":
        is_true = bool(boolean_value)
        raw_val = 100.0 if is_true else 0.0
        achievement_pct = 100.0 if is_true else 0.0
        status = "excellent" if is_true else "critical"
    else:
        # Ratio type indicator
        if denominator and denominator > 0:
            raw_val = round((numerator / denominator) * 100.0, 2)
        else:
            raw_val = 0.0

        eff_target = float(target_override) if (target_override is not None and float(target_override) > 0) else float(indicator.target_value or 100.0)
        benchmark = eff_target if eff_target > 0 else 100.0
        achievement_pct = round(min(100.0, (raw_val / benchmark) * 100.0), 2)

        if achievement_pct >= 85.0:
            status = "excellent"
        elif achievement_pct >= 65.0:
            status = "good"
        elif achievement_pct >= 40.0:
            status = "needs_improvement"
        else:
            status = "critical"

    return raw_val, achievement_pct, status

def recalculate_gp_metrics(db: Session, gp_id: int = 1):
    """
    Recalculates raw_value, achievement_percentage, and weighted_score
    for all 10 indicators of the given Gram Panchayat using effective scoped weights & targets.
    """
    eff_weights: Dict[str, float] = {}
    eff_targets: Dict[str, float] = {}
    try:
        from app.services.settings_service import resolve_effective_settings
        eff = resolve_effective_settings(db, gp_id=gp_id)["effective"]
        eff_weights = eff.get("indicator_weights") or {}
        eff_targets = eff.get("indicator_targets") or {}
    except Exception:
        pass

    data_points = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp_id).all()
    for dp in data_points:
        ind = db.query(Indicator).filter(Indicator.id == dp.indicator_id).first()
        if not ind:
            continue

        t_ovr = eff_targets.get(ind.code)
        w_eff = float(eff_weights.get(ind.code, ind.current_weight))

        raw_val, ach_pct, status = calculate_metric_achievement(
            ind,
            dp.numerator_value or 0.0,
            dp.denominator_value or 0.0,
            dp.boolean_value or False,
            target_override=t_ovr,
        )
        dp.calculated_percentage = raw_val
        dp.weighted_score = round((ach_pct / 100.0) * w_eff, 2)
        dp.status = status

    db.commit()
    try:
        from app.core.tenant_cache import tenant_cache
        tenant_cache.invalidate_gp(gp_id)
    except Exception:
        pass
    try:
        from app.services.rollup_service import refresh_gp_summary_and_ancestors
        refresh_gp_summary_and_ancestors(db, gp_id)
    except Exception:
        pass

def compute_composite_pai_score(
    data_points: List[IndicatorDataPoint],
    indicators_dict: Dict[int, Indicator],
    weight_overrides: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Calculates total score, normalized score (out of 100), star rating, and tier label.
    """
    total_score = 0.0
    total_weight = 0.0
    achieved_count = 0
    needs_action_count = 0
    ovr = weight_overrides or {}

    for dp in data_points:
        ind = indicators_dict.get(dp.indicator_id)
        weight = float(ovr.get(ind.code, ind.current_weight)) if ind else 10.0
        total_weight += weight
        total_score += dp.weighted_score

        # Check achievement vs threshold
        if dp.status in ["excellent", "good"]:
            achieved_count += 1
        else:
            needs_action_count += 1

    total_score = round(total_score, 2)
    normalized_score = round((total_score / total_weight * 100.0), 2) if total_weight > 0 else 0.0

    # Star Rating logic (LSDG Theme 4 Tiering)
    if normalized_score >= 85.0:
        star_rating = 5
        tier_label = "Harit Jal Panchayat (Exemplary - 5 Star)"
    elif normalized_score >= 70.0:
        star_rating = 4
        tier_label = "Water Secure Panchayat (Advanced - 4 Star)"
    elif normalized_score >= 55.0:
        star_rating = 3
        tier_label = "Progressive Panchayat (Moderate - 3 Star)"
    elif normalized_score >= 40.0:
        star_rating = 2
        tier_label = "Emerging Panchayat (Needs Focus - 2 Star)"
    else:
        star_rating = 1
        tier_label = "Aspirational Panchayat (Critical Intervention Required - 1 Star)"

    return {
        "total_score": total_score,
        "star_rating": star_rating,
        "tier_label": tier_label,
        "total_weight_assigned": round(total_weight, 2),
        "normalized_score": normalized_score,
        "indicators_count": len(data_points),
        "achieved_indicators": achieved_count,
        "needs_action_count": needs_action_count
    }
