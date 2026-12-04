from typing import Optional, List
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_token
from app.models.models import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Optional[User]:
    if not token:
        return None
    payload = decode_token(token)
    if not payload:
        return None
    username: str = payload.get("sub")
    if not username:
        return None
    user = db.query(User).filter(User.username == username).first()
    return user

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    payload = decode_token(token)
    if not payload:
        raise credentials_exception
    username: str = payload.get("sub")
    if not username:
        raise credentials_exception
    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active:
        raise credentials_exception
    return user

ROLE_ALIASES = {
    "gp_officer": UserRole.PANCHAYAT_OFFICER.value,
    "super_admin": UserRole.ADMIN.value,
}

HIGHER_OVERSIGHT_ROLES = {
    UserRole.BLOCK_OFFICER.value,
    UserRole.DISTRICT_OFFICER.value,
    UserRole.STATE_ADMIN.value,
    UserRole.SUPER_ADMIN.value,
}


def canonicalize_role(role: str) -> str:
    return ROLE_ALIASES.get(role, role)


def is_higher_oversight_role(user: Optional[User]) -> bool:
    return bool(user and user.role in HIGHER_OVERSIGHT_ROLES)


def forbid_higher_role_household_pii(current_user: Optional[User]) -> None:
    """Block/District/State/Super Admin oversight roles only view aggregate & indicator data, never household PII."""
    if current_user and current_user.role in HIGHER_OVERSIGHT_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Privacy restriction: Block, District, State, and Super Admin oversight roles can access aggregates and indicator-level data only (household records are restricted).",
        )


def require_roles(allowed_roles: List[str]):
    canonical_allowed = {canonicalize_role(r) for r in allowed_roles} | set(allowed_roles)

    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_canon = canonicalize_role(current_user.role)
        # Higher oversight roles are strictly read-only on child GP operational routes
        if current_user.role in (
            UserRole.BLOCK_OFFICER.value,
            UserRole.DISTRICT_OFFICER.value,
            UserRole.STATE_ADMIN.value,
        ) and current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: role '{current_user.role}' is read-only oversight above GP level.",
            )
        if current_user.role not in canonical_allowed and user_canon not in canonical_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: requires one of {allowed_roles} roles. Current role is '{current_user.role}'"
            )
        return current_user
    return role_checker
