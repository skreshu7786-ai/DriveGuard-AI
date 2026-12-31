"""Driver profiles and emergency contacts CRUD."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Driver, EmergencyContact, User, Vehicle
from app.schemas import (
    DriverCreate,
    DriverOut,
    DriverUpdate,
    EmergencyContactCreate,
    EmergencyContactOut,
)
from app.security import get_current_user, hash_password, require_roles

router = APIRouter(prefix="/api/drivers", tags=["Drivers"])


class DriverWithUserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    phone: str | None = Field(default=None, max_length=32)
    license_number: str = Field(..., min_length=3, max_length=64)
    blood_group: str | None = Field(default=None, max_length=10)
    medical_notes: str | None = None
    status: str = "active"
    emergency_consent: bool = True


def _serialize_driver(d: Driver) -> DriverOut:
    out = DriverOut.model_validate(d)
    out.vehicle_count = len(d.vehicles) if d.vehicles is not None else 0
    return out


def _can_access_driver(user: User, driver: Driver) -> bool:
    return user.role in ("admin", "responder") or driver.user_id == user.id


@router.get("", response_model=list[DriverOut])
def list_drivers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Driver).options(joinedload(Driver.user), joinedload(Driver.vehicles))
    if current_user.role == "driver":
        q = q.filter(Driver.user_id == current_user.id)
    return [_serialize_driver(d) for d in q.order_by(Driver.id.asc()).all()]


@router.get("/me", response_model=DriverOut)
def get_my_driver_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = (
        db.query(Driver)
        .options(joinedload(Driver.user), joinedload(Driver.vehicles))
        .filter(Driver.user_id == current_user.id)
        .first()
    )
    if not driver:
        raise HTTPException(status_code=404, detail="No driver profile associated with this account")
    return _serialize_driver(driver)


@router.get("/{driver_id}", response_model=DriverOut)
def get_driver(
    driver_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = (
        db.query(Driver)
        .options(joinedload(Driver.user), joinedload(Driver.vehicles))
        .filter(Driver.id == driver_id)
        .first()
    )
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    if not _can_access_driver(current_user, driver):
        raise HTTPException(status_code=403, detail="Access denied")
    return _serialize_driver(driver)


@router.post("/with-user", response_model=DriverOut, status_code=status.HTTP_201_CREATED)
def create_driver_with_user(
    payload: DriverWithUserCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    email = payload.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    if db.query(Driver).filter(Driver.license_number == payload.license_number.strip()).first():
        raise HTTPException(status_code=409, detail="License number already exists")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="driver",
        phone=payload.phone,
        is_active=True,
    )
    db.add(user)
    db.flush()

    driver = Driver(
        user_id=user.id,
        license_number=payload.license_number.strip(),
        blood_group=payload.blood_group,
        medical_notes=payload.medical_notes,
        status=payload.status,
        emergency_consent=payload.emergency_consent,
    )
    db.add(driver)
    db.commit()
    db.refresh(driver)
    loaded = (
        db.query(Driver)
        .options(joinedload(Driver.user), joinedload(Driver.vehicles))
        .filter(Driver.id == driver.id)
        .first()
    )
    return _serialize_driver(loaded)


@router.post("", response_model=DriverOut, status_code=status.HTTP_201_CREATED)
def create_driver(
    payload: DriverCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    if not db.get(User, payload.user_id):
        raise HTTPException(status_code=404, detail="User not found")
    if db.query(Driver).filter(Driver.user_id == payload.user_id).first():
        raise HTTPException(status_code=409, detail="Driver profile already exists for this user")
    if db.query(Driver).filter(Driver.license_number == payload.license_number).first():
        raise HTTPException(status_code=409, detail="License number already exists")
    driver = Driver(**payload.model_dump())
    db.add(driver)
    db.commit()
    db.refresh(driver)
    loaded = (
        db.query(Driver)
        .options(joinedload(Driver.user), joinedload(Driver.vehicles))
        .filter(Driver.id == driver.id)
        .first()
    )
    return _serialize_driver(loaded)


@router.delete("/{driver_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_driver(
    driver_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    driver = db.get(Driver, driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    # Unassign vehicles safely before removing driver profile
    db.query(Vehicle).filter(Vehicle.driver_id == driver.id).update({"driver_id": None})
    db.delete(driver)
    db.commit()


@router.patch("/{driver_id}", response_model=DriverOut)
def update_driver(
    driver_id: int,
    payload: DriverUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = db.get(Driver, driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    if current_user.role != "admin" and driver.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(driver, field, val)
    db.commit()
    db.refresh(driver)
    loaded = (
        db.query(Driver)
        .options(joinedload(Driver.user), joinedload(Driver.vehicles))
        .filter(Driver.id == driver.id)
        .first()
    )
    return _serialize_driver(loaded)


@router.get("/{driver_id}/contacts", response_model=list[EmergencyContactOut])
def list_contacts(
    driver_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = db.get(Driver, driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    if not _can_access_driver(current_user, driver):
        raise HTTPException(status_code=403, detail="Access denied")
    return (
        db.query(EmergencyContact)
        .filter(EmergencyContact.driver_id == driver_id)
        .order_by(EmergencyContact.priority.asc())
        .all()
    )


@router.post("/{driver_id}/contacts", response_model=EmergencyContactOut, status_code=status.HTTP_201_CREATED)
def add_contact(
    driver_id: int,
    payload: EmergencyContactCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = db.get(Driver, driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    if current_user.role != "admin" and driver.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    contact = EmergencyContact(driver_id=driver_id, **payload.model_dump())
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.delete("/{driver_id}/contacts/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contact(
    driver_id: int,
    contact_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    driver = db.get(Driver, driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    if current_user.role != "admin" and driver.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    c = (
        db.query(EmergencyContact)
        .filter(EmergencyContact.id == contact_id, EmergencyContact.driver_id == driver_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found")
    db.delete(c)
    db.commit()
