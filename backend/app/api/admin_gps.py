"""
Multi-Panchayat Admin Management API (/api/v1/admin/...):
- Hierarchy management: State -> District -> Block -> Gram Panchayat
- Create new GP (guaranteed to start completely empty with 0 village records)
- Approve / Suspend / Pending GP lifecycle
- Assign user memberships to one or more GPs (UserGPAccess)
"""

import re
import time
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limiter import rate_limiter
from app.core.security import get_password_hash
from app.core.tenant_cache import tenant_cache
from app.api.deps import require_roles
from app.models.models import (
    State, District, Block, GramPanchayat, User, UserGPAccess,
    Household, WaterSource, WaterBody, Task, UserRole,
    GPTheme4Summary, HierarchyRollupSummary, DataImportBatch,
)
from app.services.audit_service import log_audit_event
from app.services.backup_service import list_backups

router = APIRouter()

GP_CODE_RE = re.compile(r"^[A-Z0-9]{2,12}$")


class StateCreate(BaseModel):
    lgd_code: str = Field(..., min_length=1, max_length=20)
    name: str = Field(..., min_length=2, max_length=150)
    status: str = Field(default="approved")


class DistrictCreate(BaseModel):
    lgd_code: str = Field(..., min_length=1, max_length=20)
    state_id: int
    name: str = Field(..., min_length=2, max_length=150)
    status: str = Field(default="approved")


class BlockCreate(BaseModel):
    lgd_code: str = Field(..., min_length=1, max_length=20)
    district_id: int
    name: str = Field(..., min_length=2, max_length=150)
    status: str = Field(default="approved")


class GPCreate(BaseModel):
    lgd_code: str = Field(..., min_length=2, max_length=20)
    gp_code: str = Field(..., min_length=2, max_length=12)
    name: str = Field(..., min_length=2, max_length=150)
    block_id: Optional[int] = None
    block_name: Optional[str] = None
    district_name: Optional[str] = None
    state_name: Optional[str] = None
    pincode: Optional[str] = None
    total_population: int = Field(default=0, ge=0)
    total_households: int = Field(default=0, ge=0)
    total_wards: int = Field(default=6, ge=1, le=50)
    latitude: float = Field(default=12.90, ge=6.0, le=37.5)
    longitude: float = Field(default=80.05, ge=68.0, le=97.5)
    languages: List[str] = Field(default_factory=lambda: ["en", "ta"])
    status: str = Field(default="approved", pattern="^(pending|approved|suspended)$")


class GPStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(pending|approved|suspended)$")


class UserGPAssignmentRequest(BaseModel):
    user_id: Optional[int] = None
    username: Optional[str] = None
    email: Optional[str] = None
    full_name: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    gp_ids: List[int] = Field(..., min_length=1)
    default_gp_id: Optional[int] = None


@router.get("/hierarchy")
def get_administrative_hierarchy(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
) -> Dict[str, Any]:
    states = db.query(State).order_by(State.name.asc()).all()
    districts = db.query(District).order_by(District.name.asc()).all()
    blocks = db.query(Block).order_by(Block.name.asc()).all()
    gps = db.query(GramPanchayat).order_by(GramPanchayat.id.asc()).all()
    return {
        "states": [{"id": s.id, "lgd_code": s.lgd_code, "name": s.name, "status": s.status} for s in states],
        "districts": [
            {"id": d.id, "lgd_code": d.lgd_code, "state_id": d.state_id, "name": d.name, "status": d.status}
            for d in districts
        ],
        "blocks": [
            {"id": b.id, "lgd_code": b.lgd_code, "district_id": b.district_id, "name": b.name, "status": b.status}
            for b in blocks
        ],
        "gram_panchayats": [
            {
                "id": g.id,
                "lgd_code": g.lgd_code,
                "gp_code": g.gp_code,
                "name": g.name,
                "block_id": g.block_id,
                "block_name": g.block_name,
                "district_name": g.district_name,
                "state_name": g.state_name,
                "total_wards": g.total_wards,
                "languages": g.languages or ["en"],
                "status": g.status,
                "created_at": g.created_at.isoformat() if g.created_at else None,
            }
            for g in gps
        ],
    }


@router.post("/states", status_code=status.HTTP_201_CREATED)
def create_state(
    payload: StateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    if db.query(State).filter(State.lgd_code == payload.lgd_code.strip()).first():
        raise HTTPException(status_code=400, detail="State LGD code already exists.")
    st = State(lgd_code=payload.lgd_code.strip(), name=payload.name.strip(), status=payload.status)
    db.add(st)
    db.commit()
    db.refresh(st)
    return {"id": st.id, "lgd_code": st.lgd_code, "name": st.name, "status": st.status}


@router.post("/districts", status_code=status.HTTP_201_CREATED)
def create_district(
    payload: DistrictCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    if not db.query(State).filter(State.id == payload.state_id).first():
        raise HTTPException(status_code=404, detail="Parent state not found.")
    if db.query(District).filter(District.lgd_code == payload.lgd_code.strip()).first():
        raise HTTPException(status_code=400, detail="District LGD code already exists.")
    dist = District(
        lgd_code=payload.lgd_code.strip(),
        state_id=payload.state_id,
        name=payload.name.strip(),
        status=payload.status,
    )
    db.add(dist)
    db.commit()
    db.refresh(dist)
    return {"id": dist.id, "lgd_code": dist.lgd_code, "state_id": dist.state_id, "name": dist.name, "status": dist.status}


@router.post("/blocks", status_code=status.HTTP_201_CREATED)
def create_block(
    payload: BlockCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    if not db.query(District).filter(District.id == payload.district_id).first():
        raise HTTPException(status_code=404, detail="Parent district not found.")
    if db.query(Block).filter(Block.lgd_code == payload.lgd_code.strip()).first():
        raise HTTPException(status_code=400, detail="Block LGD code already exists.")
    blk = Block(
        lgd_code=payload.lgd_code.strip(),
        district_id=payload.district_id,
        name=payload.name.strip(),
        status=payload.status,
    )
    db.add(blk)
    db.commit()
    db.refresh(blk)
    return {"id": blk.id, "lgd_code": blk.lgd_code, "district_id": blk.district_id, "name": blk.name, "status": blk.status}


@router.get("/gps")
def list_all_gps_admin(
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
) -> List[Dict[str, Any]]:
    gps = db.query(GramPanchayat).order_by(GramPanchayat.id.asc()).offset(skip).limit(limit).all()
    results = []
    for g in gps:
        results.append({
            "id": g.id,
            "lgd_code": g.lgd_code,
            "gp_code": g.gp_code,
            "name": g.name,
            "block_id": g.block_id,
            "block_name": g.block_name,
            "district_name": g.district_name,
            "state_name": g.state_name,
            "pincode": g.pincode,
            "total_population": g.total_population,
            "total_households": g.total_households,
            "total_wards": g.total_wards,
            "latitude": g.latitude,
            "longitude": g.longitude,
            "languages": g.languages or ["en"],
            "status": g.status,
            "created_at": g.created_at.isoformat() if g.created_at else None,
            "record_counts": {
                "households": db.query(Household).filter(Household.gp_id == g.id).count(),
                "water_sources": db.query(WaterSource).filter(WaterSource.gp_id == g.id).count(),
                "water_bodies": db.query(WaterBody).filter(WaterBody.gp_id == g.id).count(),
                "tasks": db.query(Task).filter(Task.gp_id == g.id).count(),
            },
        })
    return results


@router.post("/gps", status_code=status.HTTP_201_CREATED)
def create_gram_panchayat(
    payload: GPCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    """
    Creates a new Gram Panchayat under a Block.
    Guaranteed to start completely EMPTY (0 households, 0 assets, 0 bills, 0 tasks).
    """
    clean_lgd = payload.lgd_code.strip()
    clean_code = payload.gp_code.strip().upper()
    if not GP_CODE_RE.match(clean_code):
        raise HTTPException(
            status_code=400,
            detail="gp_code must be 2-12 uppercase alphanumeric characters (e.g. 'ADP', 'MUD').",
        )
    if db.query(GramPanchayat).filter(GramPanchayat.lgd_code == clean_lgd).first():
        raise HTTPException(status_code=400, detail=f"LGD code '{clean_lgd}' already exists.")
    if db.query(GramPanchayat).filter(GramPanchayat.gp_code == clean_code).first():
        raise HTTPException(status_code=400, detail=f"GP code '{clean_code}' already exists.")

    block_name = payload.block_name
    district_name = payload.district_name
    state_name = payload.state_name

    if payload.block_id is not None:
        blk = db.query(Block).filter(Block.id == payload.block_id).first()
        if not blk:
            raise HTTPException(status_code=404, detail="Block not found.")
        dist = db.query(District).filter(District.id == blk.district_id).first()
        st = db.query(State).filter(State.id == dist.state_id).first() if dist else None
        block_name = block_name or blk.name
        district_name = district_name or (dist.name if dist else None)
        state_name = state_name or (st.name if st else None)

    gp = GramPanchayat(
        block_id=payload.block_id,
        lgd_code=clean_lgd,
        gp_code=clean_code,
        name=payload.name.strip(),
        block_name=block_name or "Block",
        district_name=district_name or "District",
        state_name=state_name or "Tamil Nadu",
        pincode=payload.pincode or "000000",
        total_population=payload.total_population,
        total_households=payload.total_households,
        total_wards=payload.total_wards,
        latitude=payload.latitude,
        longitude=payload.longitude,
        languages=payload.languages or ["en", "ta"],
        status=payload.status,
    )
    db.add(gp)
    db.flush()

    # Grant creator Admin access to manage/switch to this new empty GP
    if not db.query(UserGPAccess).filter(UserGPAccess.user_id == current_user.id, UserGPAccess.gp_id == gp.id).first():
        db.add(UserGPAccess(user_id=current_user.id, gp_id=gp.id, is_default=False))

    log_audit_event(
        db=db,
        action="CREATE_GRAM_PANCHAYAT",
        entity_type="GramPanchayat",
        entity_id=str(gp.id),
        new_values={"lgd_code": gp.lgd_code, "gp_code": gp.gp_code, "name": gp.name, "status": gp.status},
        performed_by=current_user,
        gp_id=gp.id,
    )
    db.commit()
    db.refresh(gp)
    try:
        from app.services.rollup_service import refresh_gp_summary_and_ancestors
        refresh_gp_summary_and_ancestors(db, gp.id)
    except Exception:
        pass

    return {
        "id": gp.id,
        "lgd_code": gp.lgd_code,
        "gp_code": gp.gp_code,
        "name": gp.name,
        "block_id": gp.block_id,
        "block_name": gp.block_name,
        "district_name": gp.district_name,
        "state_name": gp.state_name,
        "total_wards": gp.total_wards,
        "languages": gp.languages,
        "status": gp.status,
        "starts_empty": True,
    }


@router.put("/gps/{gp_id}/status")
def update_gp_status(
    gp_id: int,
    payload: GPStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    if not gp:
        raise HTTPException(status_code=404, detail="Gram Panchayat not found.")
    old_status = gp.status
    gp.status = payload.status
    log_audit_event(
        db=db,
        action="UPDATE_GP_STATUS",
        entity_type="GramPanchayat",
        entity_id=str(gp.id),
        old_values={"status": old_status},
        new_values={"status": payload.status},
        performed_by=current_user,
        gp_id=gp.id,
    )
    db.commit()
    try:
        from app.services.rollup_service import refresh_gp_summary_and_ancestors
        refresh_gp_summary_and_ancestors(db, gp.id)
    except Exception:
        pass
    return {"id": gp.id, "lgd_code": gp.lgd_code, "name": gp.name, "status": gp.status}


@router.get("/users")
def list_users_and_gp_access(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
) -> List[Dict[str, Any]]:
    users = db.query(User).order_by(User.id.asc()).all()
    gps = {g.id: g for g in db.query(GramPanchayat).all()}
    rows = []
    for u in users:
        accesses = db.query(UserGPAccess).filter(UserGPAccess.user_id == u.id).all()
        allowed_ids = [a.gp_id for a in accesses] or ([u.gp_id] if u.gp_id else [])
        rows.append({
            "id": u.id,
            "username": u.username,
            "full_name": u.full_name,
            "role": u.role,
            "default_gp_id": u.gp_id,
            "is_active": u.is_active,
            "allowed_gps": [
                {"id": gid, "lgd_code": gps[gid].lgd_code, "gp_code": gps[gid].gp_code, "name": gps[gid].name}
                for gid in allowed_ids if gid in gps
            ],
        })
    return rows


@router.post("/users/assign-gp")
def assign_user_to_gps(
    payload: UserGPAssignmentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin"])),
):
    """Assigns an existing user (or creates one if username/password provided) to one or more GPs."""
    valid_gps = db.query(GramPanchayat).filter(GramPanchayat.id.in_(payload.gp_ids)).all()
    if len(valid_gps) != len(set(payload.gp_ids)):
        raise HTTPException(status_code=404, detail="One or more specified Gram Panchayats do not exist.")

    default_gp_id = payload.default_gp_id or payload.gp_ids[0]
    if default_gp_id not in payload.gp_ids:
        raise HTTPException(status_code=400, detail="default_gp_id must be included in gp_ids.")

    user: Optional[User] = None
    if payload.user_id is not None:
        user = db.query(User).filter(User.id == payload.user_id).first()
    elif payload.username:
        user = db.query(User).filter(User.username == payload.username.strip()).first()

    if not user:
        if not (payload.username and payload.password):
            raise HTTPException(status_code=404, detail="User not found (provide username & password to create).")
        role_val = payload.role if payload.role in [r.value for r in UserRole] else UserRole.FIELD_WORKER.value
        clean_uname = payload.username.strip()
        user = User(
            username=clean_uname,
            email=(payload.email or f"{clean_uname}@jalsetu.local").strip(),
            full_name=payload.full_name or clean_uname,
            hashed_password=get_password_hash(payload.password),
            role=role_val,
            gp_id=default_gp_id,
            is_active=True,
        )
        db.add(user)
        db.flush()
    else:
        user.gp_id = default_gp_id
        if payload.role and payload.role in [r.value for r in UserRole]:
            user.role = payload.role

    db.query(UserGPAccess).filter(UserGPAccess.user_id == user.id).delete()
    for gid in dict.fromkeys(payload.gp_ids):
        db.add(UserGPAccess(user_id=user.id, gp_id=gid, is_default=(gid == default_gp_id)))

    log_audit_event(
        db=db,
        action="ASSIGN_USER_GP_ACCESS",
        entity_type="UserGPAccess",
        entity_id=str(user.id),
        new_values={"username": user.username, "gp_ids": payload.gp_ids, "default_gp_id": default_gp_id},
        performed_by=current_user,
        gp_id=default_gp_id,
    )
    db.commit()
    return {
        "user_id": user.id,
        "username": user.username,
        "role": user.role,
        "default_gp_id": user.gp_id,
        "assigned_gp_ids": list(dict.fromkeys(payload.gp_ids)),
    }


@router.get("/ops-status")
def get_admin_ops_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "super_admin", "state_admin"])),
) -> Dict[str, Any]:
    """Operational monitoring dashboard: DB latency, GP statuses, rollup timestamps, backups, cache & rate limits."""
    t0 = time.perf_counter()
    total_gps = db.query(GramPanchayat).count()
    approved_gps = db.query(GramPanchayat).filter(GramPanchayat.status == "approved").count()
    pending_gps = db.query(GramPanchayat).filter(GramPanchayat.status == "pending").count()
    suspended_gps = db.query(GramPanchayat).filter(GramPanchayat.status == "suspended").count()
    summary_gps = db.query(GPTheme4Summary).count()
    imports_count = db.query(DataImportBatch).count()
    latest_hier = (
        db.query(HierarchyRollupSummary)
        .order_by(HierarchyRollupSummary.computed_at.desc())
        .first()
    )
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    backups = list_backups()

    return {
        "status": "healthy",
        "db_latency_ms": db_latency_ms,
        "gram_panchayats": {
            "total": total_gps,
            "approved": approved_gps,
            "pending": pending_gps,
            "suspended": suspended_gps,
        },
        "rollups": {
            "precomputed_gp_rows": summary_gps,
            "last_refreshed_at": latest_hier.computed_at.isoformat() if latest_hier and latest_hier.computed_at else None,
        },
        "import_batches_total": imports_count,
        "backups_available": len(backups),
        "latest_backup": backups[0] if backups else None,
        "rate_limiter": rate_limiter.get_metrics(),
        "tenant_cache": tenant_cache.stats(),
    }
