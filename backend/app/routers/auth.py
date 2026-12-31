"""Authentication & profile endpoints."""
from __future__ import annotations

import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Driver, User
from app.schemas import TokenResponse, UserLogin, UserOut, UserRegister
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists"
        )

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()

    if payload.role == "driver":
        lic = (payload.license_number or f"PENDING-{secrets.token_hex(3).upper()}").strip()
        if db.query(Driver).filter(Driver.license_number == lic).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="License number already registered")
        db.add(
            Driver(
                user_id=user.id,
                license_number=lic,
                blood_group=payload.blood_group,
                status="active",
                emergency_consent=True,
            )
        )

    db.commit()
    db.refresh(user)

    token, expires_at = create_access_token(user.id, user.email, user.role)
    return TokenResponse(access_token=token, expires_at=expires_at, user=user)


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account has been deactivated"
        )

    token, expires_at = create_access_token(user.id, user.email, user.role)
    return TokenResponse(access_token=token, expires_at=expires_at, user=user)


@router.post("/logout")
def logout(current_user: User = Depends(get_current_user)):
    # Stateless JWT logout: client discards token; audit acknowledgment returned.
    return {"message": "Logged out successfully", "user_id": current_user.id}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user
