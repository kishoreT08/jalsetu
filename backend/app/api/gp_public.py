"""
Public Multi-Panchayat Routes (/api/v1/gps and /api/v1/gp/{lgd_code}/...).
All queries strictly filter by the resolved approved GP's server-side ID
and mask all personal household identifiers.
"""

from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tenant import resolve_approved_gp_by_lgd
from app.api.deps import get_current_user_optional, forbid_higher_role_household_pii
from app.models.models import (
    GramPanchayat, Indicator, IndicatorDataPoint, Household, User,
    WaterSource, WaterBody, Task, Meeting, MeetingDecision
)
from app.services.scoring_service import compute_composite_pai_score, recalculate_gp_metrics

router = APIRouter()


def _mask_name(name: str) -> str:
    if not name:
        return "Resident"
    parts = str(name).split()
    out = []
    for p in parts:
        out.append(p[0] + "*" * max(1, len(p) - 2) + (p[-1] if len(p) > 2 else ""))
    return " ".join(out)


def _serialize_gp(gp: GramPanchayat) -> Dict[str, Any]:
    return {
        "id": gp.id,
        "lgd_code": gp.lgd_code,
        "gp_code": gp.gp_code,
        "name": gp.name,
        "block_id": gp.block_id,
        "block_name": gp.block_name,
        "district_name": gp.district_name,
        "state_name": gp.state_name,
        "pincode": gp.pincode,
        "total_population": gp.total_population,
        "total_households": gp.total_households,
        "total_wards": gp.total_wards,
        "latitude": gp.latitude,
        "longitude": gp.longitude,
        "languages": gp.languages or ["en", "ta", "hi"],
        "status": gp.status or "approved",
        "is_pilot": gp.lgd_code == "224150",
    }


@router.get("/gps")
def list_approved_gram_panchayats(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Public directory of approved Gram Panchayats available in JalSetu."""
    gps = (
        db.query(GramPanchayat)
        .filter(GramPanchayat.status == "approved")
        .order_by(GramPanchayat.id.asc())
        .all()
    )
    return [_serialize_gp(gp) for gp in gps]


@router.get("/gp/{lgd_code}")
def get_public_gp_profile(lgd_code: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Public landing metadata for one approved Gram Panchayat by LGD code."""
    gp = resolve_approved_gp_by_lgd(db, lgd_code)
    recalculate_gp_metrics(db, gp.id)
    dps = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp.id).all()
    inds = {i.id: i for i in db.query(Indicator).all()}
    score = compute_composite_pai_score(dps, inds)
    return {
        **_serialize_gp(gp),
        "scorecard": score,
        "counts": {
            "households_sampled": db.query(Household).filter(Household.gp_id == gp.id).count(),
            "water_sources": db.query(WaterSource).filter(WaterSource.gp_id == gp.id).count(),
            "water_bodies": db.query(WaterBody).filter(WaterBody.gp_id == gp.id).count(),
            "tasks": db.query(Task).filter(Task.gp_id == gp.id).count(),
            "decisions": db.query(MeetingDecision).filter(MeetingDecision.gp_id == gp.id).count(),
        },
    }


@router.get("/gp/{lgd_code}/scorecard")
def get_public_gp_scorecard(lgd_code: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Public PAI Theme 4 scorecard strictly scoped to the GP identified by LGD code."""
    gp = resolve_approved_gp_by_lgd(db, lgd_code)
    recalculate_gp_metrics(db, gp.id)
    dps = db.query(IndicatorDataPoint).filter(IndicatorDataPoint.gp_id == gp.id).all()
    inds = {i.id: i for i in db.query(Indicator).order_by(Indicator.number).all()}
    score = compute_composite_pai_score(dps, inds)

    items = []
    for dp in dps:
        ind = inds.get(dp.indicator_id)
        if not ind:
            continue
        items.append({
            "indicator_id": ind.id,
            "code": ind.code,
            "number": ind.number,
            "name_en": ind.name_en,
            "name_ta": ind.name_ta,
            "name_hi": ind.name_hi,
            "calculated_percentage": dp.calculated_percentage,
            "weighted_score": dp.weighted_score,
            "status": dp.status,
            "remarks": dp.remarks,
        })
    items.sort(key=lambda x: x["number"])
    return {
        "gp": _serialize_gp(gp),
        "summary": score,
        "indicators": items,
    }


@router.get("/gp/{lgd_code}/households")
def get_public_gp_households(
    lgd_code: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> List[Dict[str, Any]]:
    """Public masked household list strictly scoped to one approved GP (blocked for higher oversight roles)."""
    forbid_higher_role_household_pii(current_user)
    gp = resolve_approved_gp_by_lgd(db, lgd_code)
    rows = (
        db.query(Household)
        .filter(Household.gp_id == gp.id)
        .order_by(Household.ward_no.asc(), Household.house_id.asc())
        .all()
    )
    return [
        {
            "id": h.id,
            "gp_id": h.gp_id,
            "house_id": h.house_id,
            "legacy_house_id": h.legacy_house_id,
            "resident_name": _mask_name(h.resident_name),
            "ward_no": h.ward_no,
            "has_tap_connection": h.has_tap_connection,
            "tap_functional": h.tap_functional,
            "daily_supply_hours": h.daily_supply_hours,
            "latitude": h.latitude,
            "longitude": h.longitude,
        }
        for h in rows
    ]


@router.get("/gp/{lgd_code}/water-assets")
def get_public_gp_water_assets(lgd_code: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Public water sources & water bodies strictly scoped to one approved GP."""
    gp = resolve_approved_gp_by_lgd(db, lgd_code)
    sources = db.query(WaterSource).filter(WaterSource.gp_id == gp.id).all()
    bodies = db.query(WaterBody).filter(WaterBody.gp_id == gp.id).all()
    return {
        "gp_id": gp.id,
        "lgd_code": gp.lgd_code,
        "water_sources": [
            {
                "id": s.id,
                "source_code": s.source_code,
                "name": s.name,
                "source_type": s.source_type,
                "ward_no": s.ward_no,
                "capacity_litres": s.capacity_litres,
                "is_functional": s.is_functional,
                "water_quality_status": s.water_quality_status,
                "latitude": s.latitude,
                "longitude": s.longitude,
            }
            for s in sources
        ],
        "water_bodies": [
            {
                "id": b.id,
                "body_code": b.body_code,
                "name": b.name,
                "body_type": b.body_type,
                "area_hectares": b.area_hectares,
                "storage_capacity_mcft": b.storage_capacity_mcft,
                "is_desilted": b.is_desilted,
                "needs_repair": b.needs_repair,
                "latitude": b.latitude,
                "longitude": b.longitude,
            }
            for b in bodies
        ],
    }


@router.get("/gp/{lgd_code}/tasks")
def get_public_gp_tasks(lgd_code: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Public remedial tasks strictly scoped to one approved GP."""
    gp = resolve_approved_gp_by_lgd(db, lgd_code)
    tasks = db.query(Task).filter(Task.gp_id == gp.id).order_by(Task.created_at.desc()).all()
    inds = {i.id: i.code for i in db.query(Indicator).all()}
    return [
        {
            "id": t.id,
            "gp_id": t.gp_id,
            "title": t.title,
            "indicator_code": inds.get(t.indicator_id),
            "status": t.status,
            "priority": t.priority,
            "due_date": t.due_date.isoformat() if t.due_date else None,
        }
        for t in tasks
    ]


@router.get("/gp/{lgd_code}/decisions")
def get_public_gp_decisions(lgd_code: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """Public Gram Sabha decisions strictly scoped to one approved GP."""
    gp = resolve_approved_gp_by_lgd(db, lgd_code)
    decisions = (
        db.query(MeetingDecision)
        .filter(MeetingDecision.gp_id == gp.id)
        .order_by(MeetingDecision.id.desc())
        .all()
    )
    meetings = {m.id: m for m in db.query(Meeting).filter(Meeting.gp_id == gp.id).all()}
    return [
        {
            "id": d.id,
            "gp_id": d.gp_id,
            "resolution_number": d.resolution_number,
            "agenda_topic": d.agenda_topic,
            "decision_summary": d.decision_summary,
            "status": d.status,
            "meeting_title": meetings[d.meeting_id].title if d.meeting_id in meetings else None,
            "meeting_date": meetings[d.meeting_id].meeting_date.isoformat() if d.meeting_id in meetings and meetings[d.meeting_id].meeting_date else None,
        }
        for d in decisions
    ]
