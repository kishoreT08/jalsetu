from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import (
    Indicator, IndicatorDataPoint, IndicatorStatusLog, GramPanchayat, User
)
from app.schemas.schemas import (
    IndicatorResponse, IndicatorDataPointResponse, IndicatorDataPointUpdate,
    IndicatorWeightsUpdateRequest, IndicatorStatusLogResponse, CompositeScoreResponse
)
from app.services.scoring_service import (
    calculate_metric_achievement, recalculate_gp_metrics, compute_composite_pai_score
)
from app.services.domain_actions import apply_indicator_update, DomainValidationError
from app.services.audit_service import log_audit_event
from app.api.deps import get_current_user, require_roles
from app.core.tenant import (
    TenantContext, get_tenant_context, require_authenticated_tenant,
    scoped_query, get_scoped_or_404
)

router = APIRouter()

@router.get("", response_model=List[IndicatorResponse])
def get_all_indicators(db: Session = Depends(get_db)):
    """List the 10 PAI Theme 4 indicators with English, Tamil, and Hindi titles."""
    indicators = db.query(Indicator).order_by(Indicator.number).all()
    return indicators

@router.get("/metrics", response_model=List[IndicatorDataPointResponse])
def get_current_metrics(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Fetch current metric values and weighted scores for all 10 indicators of active GP."""
    recalculate_gp_metrics(db, tenant.gp_id)
    eff_targets = {}
    eff_weights = {}
    try:
        from app.services.settings_service import resolve_effective_settings
        eff = resolve_effective_settings(db, gp_id=tenant.gp_id)["effective"]
        eff_targets = eff.get("indicator_targets") or {}
        eff_weights = eff.get("indicator_weights") or {}
    except Exception:
        pass
    data_points = scoped_query(db, IndicatorDataPoint, tenant.gp_id).all()
    
    results = []
    for dp in data_points:
        ind = db.query(Indicator).filter(Indicator.id == dp.indicator_id).first()
        recorder = db.query(User).filter(User.id == dp.recorded_by_id).first() if dp.recorded_by_id else None
        
        raw_val = dp.calculated_percentage
        eff_target = float(eff_targets.get(ind.code, ind.target_value)) if ind else 100.0
        eff_weight = float(eff_weights.get(ind.code, ind.current_weight)) if ind else 10.0
        ach_pct = 100.0 if (ind and ind.indicator_type == "boolean" and dp.boolean_value) else raw_val
        if ind and ind.indicator_type == "ratio" and eff_target > 0:
            ach_pct = round(min(100.0, (raw_val / eff_target) * 100.0), 2)
        
        results.append(IndicatorDataPointResponse(
            id=dp.id,
            indicator_id=dp.indicator_id,
            gp_id=dp.gp_id,
            indicator_code=ind.code if ind else f"IND_{dp.indicator_id}",
            indicator_number=ind.number if ind else 0,
            name_en=ind.name_en if ind else "",
            name_ta=ind.name_ta if ind else "",
            name_hi=ind.name_hi if ind else "",
            category=ind.category if ind else "",
            indicator_type=ind.indicator_type if ind else "ratio",
            unit=ind.unit if ind else "%",
            target_value=eff_target,
            weight=eff_weight,
            numerator_value=dp.numerator_value,
            denominator_value=dp.denominator_value,
            boolean_value=dp.boolean_value,
            raw_value=dp.calculated_percentage,
            achievement_percentage=ach_pct,
            weighted_score=dp.weighted_score,
            status=dp.status,
            period_year=dp.period_year,
            period_month=dp.period_month,
            remarks=dp.remarks,
            recorded_by_name=recorder.full_name if recorder else "Panchayat Secretary",
            recorded_at=dp.recorded_at
        ))
    return results

@router.get("/score", response_model=CompositeScoreResponse)
def get_composite_score(
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Computes overall PAI Theme 4 composite score and star rating strictly for the active GP."""
    recalculate_gp_metrics(db, tenant.gp_id)
    eff_targets = {}
    eff_weights = {}
    try:
        from app.services.settings_service import resolve_effective_settings
        eff = resolve_effective_settings(db, gp_id=tenant.gp_id)["effective"]
        eff_targets = eff.get("indicator_targets") or {}
        eff_weights = eff.get("indicator_weights") or {}
    except Exception:
        pass
    data_points = scoped_query(db, IndicatorDataPoint, tenant.gp_id).all()
    indicators = db.query(Indicator).all()
    ind_dict = {i.id: i for i in indicators}

    score_data = compute_composite_pai_score(data_points, ind_dict, weight_overrides=eff_weights)
    
    enriched_metrics = []
    for dp in data_points:
        ind = ind_dict.get(dp.indicator_id)
        recorder = db.query(User).filter(User.id == dp.recorded_by_id).first() if dp.recorded_by_id else None
        
        raw_val = dp.calculated_percentage
        eff_target = float(eff_targets.get(ind.code, ind.target_value)) if ind else 100.0
        eff_weight = float(eff_weights.get(ind.code, ind.current_weight)) if ind else 10.0
        ach_pct = 100.0 if (ind and ind.indicator_type == "boolean" and dp.boolean_value) else raw_val
        if ind and ind.indicator_type == "ratio" and eff_target > 0:
            ach_pct = round(min(100.0, (raw_val / eff_target) * 100.0), 2)

        enriched_metrics.append(IndicatorDataPointResponse(
            id=dp.id,
            indicator_id=dp.indicator_id,
            gp_id=dp.gp_id,
            indicator_code=ind.code if ind else "",
            indicator_number=ind.number if ind else 0,
            name_en=ind.name_en if ind else "",
            name_ta=ind.name_ta if ind else "",
            name_hi=ind.name_hi if ind else "",
            category=ind.category if ind else "",
            indicator_type=ind.indicator_type if ind else "ratio",
            unit=ind.unit if ind else "%",
            target_value=eff_target,
            weight=eff_weight,
            numerator_value=dp.numerator_value,
            denominator_value=dp.denominator_value,
            boolean_value=dp.boolean_value,
            raw_value=dp.calculated_percentage,
            achievement_percentage=ach_pct,
            weighted_score=dp.weighted_score,
            status=dp.status,
            period_year=dp.period_year,
            period_month=dp.period_month,
            remarks=dp.remarks,
            recorded_by_name=recorder.full_name if recorder else "Panchayat Secretary",
            recorded_at=dp.recorded_at
        ))

    score_data["metrics"] = enriched_metrics
    return CompositeScoreResponse(**score_data)

@router.put("/metrics/{metric_id}", response_model=IndicatorDataPointResponse)
def update_indicator_metric(
    metric_id: int,
    payload: IndicatorDataPointUpdate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "gp_officer", "admin", "super_admin"]))
):
    """Update numerator/denominator or boolean status for an indicator (strictly within session GP)."""
    get_scoped_or_404(db, IndicatorDataPoint, metric_id, tenant.gp_id, label="IndicatorDataPoint")
    try:
        res = apply_indicator_update(
            db=db,
            current_user=current_user,
            indicator_ref=payload.indicator_code,
            numerator_value=payload.numerator_value,
            denominator_value=payload.denominator_value,
            boolean_value=payload.boolean_value,
            remarks=payload.remarks,
            metric_id=metric_id,
            gp_id=tenant.gp_id,
            audit_source="ui",
        )
    except DomainValidationError as exc:
        msg = str(exc)
        status_code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=status_code, detail=msg)

    dp = res["dp"]
    indicator = res["indicator"]
    ach_pct = res["achievement_percentage"]

    return IndicatorDataPointResponse(
        id=dp.id,
        indicator_id=dp.indicator_id,
        gp_id=dp.gp_id,
        indicator_code=indicator.code,
        indicator_number=indicator.number,
        name_en=indicator.name_en,
        name_ta=indicator.name_ta,
        name_hi=indicator.name_hi,
        category=indicator.category,
        indicator_type=indicator.indicator_type,
        unit=indicator.unit,
        target_value=indicator.target_value,
        weight=indicator.current_weight,
        numerator_value=dp.numerator_value,
        denominator_value=dp.denominator_value,
        boolean_value=dp.boolean_value,
        raw_value=dp.calculated_percentage,
        achievement_percentage=ach_pct,
        weighted_score=dp.weighted_score,
        status=dp.status,
        period_year=dp.period_year,
        period_month=dp.period_month,
        remarks=dp.remarks,
        recorded_by_name=current_user.full_name,
        recorded_at=dp.recorded_at
    )

@router.post("/data-entry", response_model=IndicatorDataPointResponse)
def post_indicator_data_entry(
    payload: IndicatorDataPointUpdate,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "gp_officer", "admin", "super_admin"]))
):
    """Direct field worker and officer indicator data entry by code (tenant-scoped)."""
    if not payload.indicator_code:
        raise HTTPException(status_code=400, detail="indicator_code is required for data entry")
    
    indicator = db.query(Indicator).filter(Indicator.code == payload.indicator_code).first()
    if not indicator:
        raise HTTPException(status_code=404, detail=f"Indicator {payload.indicator_code} not found")

    dp = scoped_query(db, IndicatorDataPoint, tenant.gp_id).filter(
        IndicatorDataPoint.indicator_id == indicator.id,
    ).first()

    if not dp:
        dp = IndicatorDataPoint(
            indicator_id=indicator.id,
            gp_id=tenant.gp_id,
            recorded_by_id=current_user.id
        )
        db.add(dp)
        db.flush()

    return update_indicator_metric(dp.id, payload, db, tenant, current_user)


@router.put("/weights")
def update_scoring_weights(
    payload: IndicatorWeightsUpdateRequest,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(require_authenticated_tenant),
    current_user: User = Depends(require_roles(["panchayat_officer", "admin"]))
):
    """Configure scoring weights for indicators."""
    weight_changes = {}
    for item in payload.weights:
        ind = db.query(Indicator).filter(Indicator.code == item.indicator_code).first()
        if ind:
            old_w = ind.current_weight
            ind.current_weight = item.weight
            weight_changes[item.indicator_code] = {"old": old_w, "new": item.weight}

    db.commit()
    recalculate_gp_metrics(db, gp_id=tenant.gp_id)

    log_audit_event(
        db=db,
        gp_id=tenant.gp_id,
        action="UPDATE_WEIGHTS",
        entity_type="IndicatorWeights",
        entity_id="ALL",
        old_values=None,
        new_values={"reason": payload.reason, "changes": weight_changes},
        performed_by=current_user
    )

    return {
        "message": "Scoring weights updated successfully",
        "updated_weights": {w.indicator_code: w.weight for w in payload.weights}
    }

@router.get("/status-log/{indicator_code}", response_model=List[IndicatorStatusLogResponse])
@router.get("/history/{indicator_code}", response_model=List[IndicatorStatusLogResponse])
def get_indicator_status_log(
    indicator_code: str,
    db: Session = Depends(get_db),
    tenant: TenantContext = Depends(get_tenant_context),
):
    """Fetch status logs and historical audit trail for an indicator strictly within the active GP."""
    ind = db.query(Indicator).filter(Indicator.code == indicator_code).first()
    if not ind:
        raise HTTPException(status_code=404, detail="Indicator not found")
    logs = scoped_query(db, IndicatorStatusLog, tenant.gp_id).filter(
        IndicatorStatusLog.indicator_id == ind.id
    ).order_by(IndicatorStatusLog.created_at.asc()).all()
    return logs

