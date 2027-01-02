"""Vehicle management and ESP32 API key rotation endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import Driver, User, Vehicle
from app.schemas import VehicleCreate, VehicleOut, VehicleUpdate
from app.security import generate_device_api_key, get_current_user, require_roles

router = APIRouter(prefix="/api/vehicles", tags=["Vehicles"])


def _serialize_vehicle(v: Vehicle) -> VehicleOut:
    _refresh_connection_flag(v)
    out = VehicleOut.model_validate(v)
    if v.driver:
        out.driver_license = v.driver.license_number
        if v.driver.user:
            out.driver_name = v.driver.user.full_name
    return out


def _refresh_connection_flag(vehicle: Vehicle) -> Vehicle:
    timeout_s = get_settings().sensor_connection_timeout_seconds
    if vehicle.last_seen_at is None:
        vehicle.is_connected = False
    else:
        last_seen = vehicle.last_seen_at
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - last_seen).total_seconds()
        vehicle.is_connected = age <= timeout_s
    return vehicle


@router.get("", response_model=list[VehicleOut])
def list_vehicles(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Vehicle).options(joinedload(Vehicle.driver).joinedload(Driver.user))
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver:
            return []
        q = q.filter(Vehicle.driver_id == driver.id)
    rows = q.order_by(Vehicle.id.asc()).all()
    return [_serialize_vehicle(v) for v in rows]


@router.get("/{vehicle_id}", response_model=VehicleOut)
def get_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    v = (
        db.query(Vehicle)
        .options(joinedload(Vehicle.driver).joinedload(Driver.user))
        .filter(Vehicle.id == vehicle_id)
        .first()
    )
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver or v.driver_id != driver.id:
            raise HTTPException(status_code=403, detail="Access denied")
    return _serialize_vehicle(v)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_vehicle(
    payload: VehicleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "driver")),
):
    if db.query(Vehicle).filter(Vehicle.plate_number == payload.plate_number).first():
        raise HTTPException(status_code=409, detail="Plate number already exists")
    if db.query(Vehicle).filter(Vehicle.esp32_device_id == payload.esp32_device_id).first():
        raise HTTPException(status_code=409, detail="ESP32 device ID already registered")

    data = payload.model_dump()
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver:
            raise HTTPException(status_code=400, detail="Driver profile required")
        data["driver_id"] = driver.id
    elif data.get("driver_id") is not None and not db.get(Driver, data["driver_id"]):
        raise HTTPException(status_code=404, detail="Driver not found")

    raw_key, key_hash = generate_device_api_key()
    vehicle = Vehicle(**data, api_key_hash=key_hash)
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return {
        "vehicle": VehicleOut.model_validate(vehicle),
        "device_api_key": raw_key,
        "warning": "Store this ESP32 X-Device-Key securely; it will not be shown again.",
    }


@router.patch("/{vehicle_id}", response_model=VehicleOut)
def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "driver")),
):
    v = db.get(Vehicle, vehicle_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver or v.driver_id != driver.id:
            raise HTTPException(status_code=403, detail="Access denied")
    for field, val in payload.model_dump(exclude_unset=True).items():
        if field == "driver_id" and current_user.role != "admin":
            continue
        setattr(v, field, val)
    db.commit()
    db.refresh(v)
    loaded = (
        db.query(Vehicle)
        .options(joinedload(Vehicle.driver).joinedload(Driver.user))
        .filter(Vehicle.id == v.id)
        .first()
    )
    return _serialize_vehicle(loaded)


@router.post("/{vehicle_id}/rotate-device-key")
def rotate_device_key(
    vehicle_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    v = db.get(Vehicle, vehicle_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    raw_key, key_hash = generate_device_api_key()
    v.api_key_hash = key_hash
    db.commit()
    return {
        "vehicle_id": v.id,
        "esp32_device_id": v.esp32_device_id,
        "device_api_key": raw_key,
        "warning": "Previous device key is invalidated. Update ESP32 firmware configuration.",
    }


@router.delete("/{vehicle_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle(
    vehicle_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    v = db.get(Vehicle, vehicle_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    db.delete(v)
    db.commit()
