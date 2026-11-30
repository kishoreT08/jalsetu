from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token
from app.models.models import User, UserRole
from app.schemas.schemas import UserLogin, UserCreate, UserResponse, Token
from app.api.deps import get_current_user

router = APIRouter()

@router.post("/login", response_model=Token)
def login(login_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == login_data.username).first()
    if not user or not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user account"
        )
    access_token = create_access_token(subject=user.username, role=user.role)
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@router.post("/register", response_model=UserResponse)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(
        (User.username == user_in.username) | (User.email == user_in.email)
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username or email already registered"
        )
    
    new_user = User(
        username=user_in.username,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        phone=user_in.phone,
        role=user_in.role if user_in.role in [r.value for r in UserRole] else UserRole.RESIDENT.value,
        ward_no=user_in.ward_no,
        house_id=user_in.house_id
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.get("/demo-users")
def get_demo_users():
    """
    Convenience endpoint for UI quick role switching in the pilot demo.
    """
    return [
        {
            "role": "resident",
            "title": "Resident (Villager)",
            "username": "resident_karasangal",
            "password": "password123",
            "name": "K. Murugan",
            "description": "Public transparency portal, masked citizen privacy, voice assistant, grievance submission"
        },
        {
            "role": "field_worker",
            "title": "Field Worker (Jal Bandhu / Pump Operator)",
            "username": "worker_karasangal",
            "password": "password123",
            "name": "S. Selvam (Pump Operator)",
            "description": "Log FTK water tests, report leak repairs, asset inspections"
        },
        {
            "role": "panchayat_officer",
            "title": "Panchayat Officer (Secretary / President)",
            "username": "officer_karasangal",
            "password": "password123",
            "name": "R. Karpagam (Panchayat Secretary)",
            "description": "Verify metrics, unmasked household names, approve logs, Gram Sabha reports"
        },
        {
            "role": "admin",
            "title": "System Admin (BDO / District Admin)",
            "username": "admin_karasangal",
            "password": "password123",
            "name": "District Admin (Kancheepuram)",
            "description": "Configure indicator scoring weights, manage users, review audit trails"
        }
    ]
