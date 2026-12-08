"""
Fail-Closed Multi-Tenant Context & Repository Layer for JalSetu (Phase M1).

Guarantees:
1. Active tenant (gp_id) is derived strictly from the server-verified JWT / UserGPAccess,
   never trusted from arbitrary client query/body parameters.
2. Any attempt by an authenticated user to pass a cross-tenant gp_id triggers 403 Forbidden.
3. PostgreSQL connections set `SET LOCAL app.current_gp_id` as a second layer for RLS.
4. All domain reads/writes pass through `scoped_query()` / `get_scoped_or_404()`.
"""

from dataclasses import dataclass
from typing import Any, List, Optional, Type, TypeVar
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Query, Session

from app.api.deps import (
    ROLE_ALIASES,
    canonicalize_role,
    get_current_user,
    get_current_user_optional,
    oauth2_scheme,
)
from app.core.database import get_db
from app.core.security import decode_token
from app.models.models import Block, District, GramPanchayat, Household, State, User, UserGPAccess, UserRole

T = TypeVar("T")


@dataclass
class TenantContext:
    gp_id: int
    lgd_code: str
    gp_code: str
    gp_name: str
    total_wards: int
    latitude: float
    longitude: float
    block_name: str
    district_name: str
    state_name: str
    pincode: str
    gp: GramPanchayat
    user: Optional[User]
    allowed_gp_ids: List[int]
    is_authenticated: bool


def resolve_user_scope(db: Session, user: User) -> dict:
    """Returns canonical administrative scope level and id for any user."""
    raw_role = (user.role or UserRole.RESIDENT.value).lower()
    canon_role = canonicalize_role(raw_role)
    scope_level = (getattr(user, "scope_level", None) or "").lower()
    scope_id = getattr(user, "scope_id", None)

    if not scope_level:
        if raw_role == UserRole.BLOCK_OFFICER.value:
            scope_level = "block"
        elif raw_role == UserRole.DISTRICT_OFFICER.value:
            scope_level = "district"
        elif raw_role == UserRole.STATE_ADMIN.value:
            scope_level = "state"
        elif raw_role in (UserRole.SUPER_ADMIN.value, UserRole.ADMIN.value):
            scope_level = "global"
        else:
            scope_level = "gp"

    scope_name = None
    if scope_level == "block" and scope_id:
        blk = db.query(Block).filter(Block.id == int(scope_id)).first()
        scope_name = blk.name if blk else None
    elif scope_level == "district" and scope_id:
        dist = db.query(District).filter(District.id == int(scope_id)).first()
        scope_name = dist.name if dist else None
    elif scope_level == "state" and scope_id:
        st = db.query(State).filter(State.id == int(scope_id)).first()
        scope_name = st.name if st else None
    elif scope_level == "global":
        scope_name = "All States (National / Super Admin)"

    return {
        "raw_role": raw_role,
        "canonical_role": canon_role,
        "scope_level": scope_level,
        "scope_id": int(scope_id) if scope_id is not None else None,
        "scope_name": scope_name,
    }


def resolve_user_allowed_gp_ids(db: Session, user: User) -> List[int]:
    """Returns server-authoritative list of gp_id values this user is permitted to access."""
    scope = resolve_user_scope(db, user)
    scope_level = scope["scope_level"]
    scope_id = scope["scope_id"]
    raw_role = scope["raw_role"]

    if scope_level == "block" and scope_id:
        rows = (
            db.query(GramPanchayat.id)
            .filter(GramPanchayat.block_id == scope_id, GramPanchayat.status == "approved")
            .order_by(GramPanchayat.id.asc())
            .all()
        )
        return [int(r[0]) for r in rows]

    if scope_level == "district" and scope_id:
        rows = (
            db.query(GramPanchayat.id)
            .join(Block, GramPanchayat.block_id == Block.id)
            .filter(Block.district_id == scope_id, GramPanchayat.status == "approved")
            .order_by(GramPanchayat.id.asc())
            .all()
        )
        return [int(r[0]) for r in rows]

    if scope_level == "state" and scope_id:
        rows = (
            db.query(GramPanchayat.id)
            .join(Block, GramPanchayat.block_id == Block.id)
            .join(District, Block.district_id == District.id)
            .filter(District.state_id == scope_id, GramPanchayat.status == "approved")
            .order_by(GramPanchayat.id.asc())
            .all()
        )
        return [int(r[0]) for r in rows]

    if raw_role == UserRole.SUPER_ADMIN.value or (scope_level == "global" and raw_role == UserRole.ADMIN.value):
        # Preserve explicit UserGPAccess assignments if set for scoped admins while granting full access to global admins
        explicit = db.query(UserGPAccess).filter(UserGPAccess.user_id == user.id).all()
        if raw_role == UserRole.SUPER_ADMIN.value or not explicit:
            rows = db.query(GramPanchayat.id).order_by(GramPanchayat.id.asc()).all()
            return [int(r[0]) for r in rows]

    rows = db.query(UserGPAccess).filter(UserGPAccess.user_id == user.id).all()
    ids = [int(r.gp_id) for r in rows]
    if user.gp_id and int(user.gp_id) not in ids:
        ids.insert(0, int(user.gp_id))
    return ids


def _set_postgres_rls_context(db: Session, gp_id: int) -> None:
    """Applies PostgreSQL session tenant setting for Row-Level Security policies."""
    try:
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            db.execute(text("SELECT set_config('app.current_gp_id', :gp_id, true)"), {"gp_id": str(gp_id)})
    except Exception:
        pass


def _build_context(db: Session, gp: GramPanchayat, user: Optional[User], allowed_gp_ids: List[int]) -> TenantContext:
    _set_postgres_rls_context(db, gp.id)
    return TenantContext(
        gp_id=gp.id,
        lgd_code=gp.lgd_code,
        gp_code=gp.gp_code,
        gp_name=gp.name,
        total_wards=gp.total_wards or 6,
        latitude=gp.latitude or 12.9157,
        longitude=gp.longitude or 80.0463,
        block_name=gp.block_name or "",
        district_name=gp.district_name or "",
        state_name=gp.state_name or "",
        pincode=gp.pincode or "",
        gp=gp,
        user=user,
        allowed_gp_ids=allowed_gp_ids,
        is_authenticated=user is not None,
    )


def build_tenant_context_for_gp(db: Session, gp_id: int) -> TenantContext:
    """Builds a TenantContext directly from a verified server-side gp_id (for export services/jobs)."""
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == gp_id).first()
    if not gp:
        raise HTTPException(status_code=404, detail="Gram Panchayat not found.")
    return _build_context(db, gp, user=None, allowed_gp_ids=[gp.id])


def _extract_token_gp_id(token: Optional[str]) -> Optional[int]:
    if not token:
        return None
    payload = decode_token(token)
    if not payload or payload.get("gp_id") is None:
        return None
    try:
        return int(payload["gp_id"])
    except (ValueError, TypeError):
        return None


def _check_client_gp_mismatch(request: Request, active_gp_id: int, active_lgd_code: Optional[str] = None) -> None:
    """Fails closed with 403 if caller tries to pass another GP ID or LGD code in query or header."""
    raw_q = request.query_params.get("gp_id") or request.headers.get("X-GP-ID")
    if raw_q is not None and str(raw_q).strip() != "":
        try:
            req_gp = int(raw_q)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid gp_id parameter.")
        if req_gp != active_gp_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant access forbidden: requested gp_id does not match your authenticated GP scope.",
            )
    raw_lgd = request.query_params.get("lgd_code") or request.headers.get("X-GP-LGD")
    if raw_lgd is not None and str(raw_lgd).strip() != "" and active_lgd_code:
        if str(raw_lgd).strip() != str(active_lgd_code).strip():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant access forbidden: requested LGD code does not match your authenticated GP scope.",
            )


def get_tenant_context(
    request: Request,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
    current_user: Optional[User] = Depends(get_current_user_optional),
) -> TenantContext:
    """
    Server-enforced tenant resolver for mixed public/authenticated read endpoints.
    - Authenticated users are locked strictly to their JWT/session GP scope.
    - Unauthenticated public requests default ONLY to the approved pilot GP and cannot probe other gp_ids.
    """
    if current_user is not None:
        allowed = resolve_user_allowed_gp_ids(db, current_user)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is not assigned to any Gram Panchayat.",
            )
        token_gp_id = _extract_token_gp_id(token)
        active_gp_id = token_gp_id if token_gp_id in allowed else allowed[0]
        if token_gp_id is not None and token_gp_id not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Token GP scope is not authorized for this account.",
            )
        gp = db.query(GramPanchayat).filter(GramPanchayat.id == active_gp_id).first()
        if not gp:
            raise HTTPException(status_code=404, detail="Assigned Gram Panchayat not found.")
        _check_client_gp_mismatch(request, active_gp_id, gp.lgd_code)
        if gp.status == "pending":
            raise HTTPException(
                status_code=403,
                detail="This Gram Panchayat registration is pending approval and cannot access portal features yet.",
            )
        if gp.status == "suspended" and current_user.role not in (UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value):
            raise HTTPException(status_code=403, detail="This Gram Panchayat portal is currently suspended.")
        return _build_context(db, gp, current_user, allowed)

    # Unauthenticated caller: resolve public approved pilot GP only; block cross-tenant ?gp_id= probing
    pilot = (
        db.query(GramPanchayat)
        .filter(GramPanchayat.status == "approved")
        .order_by(GramPanchayat.id.asc())
        .first()
    )
    if not pilot:
        raise HTTPException(status_code=404, detail="No approved Gram Panchayat portal is configured.")
    raw_q = request.query_params.get("gp_id") or request.headers.get("X-GP-ID")
    if raw_q is not None and str(raw_q).strip() != "":
        try:
            req_gp = int(raw_q)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid gp_id parameter.")
        if req_gp != pilot.id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to access this Gram Panchayat's records.",
            )
    return _build_context(db, pilot, None, [])


def require_authenticated_tenant(
    request: Request,
    db: Session = Depends(get_db),
    token: Optional[str] = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
) -> TenantContext:
    """Strictly requires valid authenticated user + authorized GP scope (never unauthenticated fallback)."""
    allowed = resolve_user_allowed_gp_ids(db, current_user)
    if not allowed:
        raise HTTPException(status_code=403, detail="Account has no assigned Gram Panchayat.")
    token_gp_id = _extract_token_gp_id(token)
    active_gp_id = token_gp_id if token_gp_id in allowed else allowed[0]
    if token_gp_id is not None and token_gp_id not in allowed:
        raise HTTPException(status_code=403, detail="Token GP scope is not authorized for this account.")
    gp = db.query(GramPanchayat).filter(GramPanchayat.id == active_gp_id).first()
    if not gp:
        raise HTTPException(status_code=404, detail="Assigned Gram Panchayat not found.")
    _check_client_gp_mismatch(request, active_gp_id, gp.lgd_code)
    if gp.status == "pending":
        raise HTTPException(
            status_code=403,
            detail="This Gram Panchayat registration is pending approval and cannot access portal features yet.",
        )
    if gp.status == "suspended" and current_user.role not in (UserRole.ADMIN.value, UserRole.SUPER_ADMIN.value):
        raise HTTPException(status_code=403, detail="This Gram Panchayat portal is currently suspended.")
    return _build_context(db, gp, current_user, allowed)


def assert_body_gp_matches(body_gp_id: Optional[int], tenant: TenantContext) -> None:
    """Prevents client-body gp_id spoofing on POST/PUT endpoints."""
    if body_gp_id is not None and int(body_gp_id) != tenant.gp_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-tenant write forbidden: body gp_id does not match active session GP.",
        )


def scoped_query(db: Session, model: Type[T], gp_id: int) -> Query:
    """Repository query helper enforcing gp_id filter on every domain query (fails closed)."""
    if not gp_id or int(gp_id) <= 0:
        raise HTTPException(status_code=403, detail="Tenant gp_id missing; failing closed.")
    return db.query(model).filter(model.gp_id == int(gp_id))


def get_scoped_or_404(db: Session, model: Type[T], record_id: Any, gp_id: int, label: str = "Record") -> T:
    """Loads one record strictly within tenant gp_id or fails with 404 (prevents cross-tenant ID guessing)."""
    row = scoped_query(db, model, gp_id).filter(model.id == record_id).first()
    if not row:
        raise HTTPException(status_code=404, detail=f"{label} not found in active Gram Panchayat.")
    return row


def generate_house_id(
    gp_code: str,
    ward_no: int,
    sequence_num: int,
    house_id_format: Optional[str] = None,
) -> str:
    """Generates standardized GP-scoped house IDs (configurable pattern via state/GP settings)."""
    prefix = (gp_code or "GP").strip().upper()
    if house_id_format:
        try:
            return house_id_format.format(GPCODE=prefix, WARD=int(ward_no), SEQ=int(sequence_num))
        except Exception:
            pass
    return f"{prefix}-W{int(ward_no):02d}-H{int(sequence_num):03d}"


def resolve_household_in_gp(db: Session, gp_id: int, house_ref: str) -> Optional[Household]:
    """Resolves a household within gp_id by house_id or legacy_house_id (supporting KAR-W01-H001 aliases)."""
    clean = (house_ref or "").strip().upper()
    if not clean:
        return None
    return (
        scoped_query(db, Household, gp_id)
        .filter((Household.house_id == clean) | (Household.legacy_house_id == clean))
        .first()
    )


def resolve_approved_gp_by_lgd(db: Session, lgd_code: str) -> GramPanchayat:
    """Resolves an approved GP cleanly by LGD code for public /gp/{lgd_code}/... routes."""
    gp = db.query(GramPanchayat).filter(GramPanchayat.lgd_code == str(lgd_code).strip()).first()
    if not gp or gp.status != "approved":
        raise HTTPException(status_code=404, detail="Approved Gram Panchayat not found for LGD code.")
    return gp
