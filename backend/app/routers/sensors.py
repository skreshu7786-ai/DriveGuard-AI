"""IoT ESP32 + MPU6050 + GPS sensor ingestion & simulation router."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Driver, SensorReading, User, Vehicle
from app.schemas import (
    AccidentOut,
    SensorBatchIngest,
    SensorReadingIngest,
    SensorReadingOut,
    SimulatorRunRequest,
)
from app.security import get_current_user, verify_sensor_ingest_auth
from app.services.accident_fusion import evaluate_and_create_accident
from app.services.config_service import get_config_value
from app.services.geo_resources import select_best_resources_for_accident
from app.services.notification_service import dispatch_accident_notifications
from app.services.routing_service import compute_and_save_route
from app.services.sensor_processor import compute_magnitudes, evaluate_reading_anomaly
from app.services.simulator import generate_simulated_readings
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/sensors", tags=["IoT Sensors"])


def _persist_reading(
    db: Session, payload: SensorReadingIngest, vehicle: Vehicle, sensor_cfg: dict
) -> tuple[SensorReading, bool]:
    # Idempotency check via event_id
    if payload.event_id:
        existing = db.query(SensorReading).filter(SensorReading.event_id == payload.event_id).first()
        if existing:
            return existing, True

    accel_mag, gyro_mag = compute_magnitudes(
        payload.accel_x, payload.accel_y, payload.accel_z,
        payload.gyro_x, payload.gyro_y, payload.gyro_z,
    )
    is_anomalous, flags = evaluate_reading_anomaly(accel_mag, gyro_mag, sensor_cfg)
    now = datetime.now(timezone.utc)
    dev_ts = payload.device_timestamp or now

    rec = SensorReading(
        vehicle_id=vehicle.id,
        event_id=payload.event_id,
        accel_x=payload.accel_x,
        accel_y=payload.accel_y,
        accel_z=payload.accel_z,
        accel_magnitude_g=accel_mag,
        gyro_x=payload.gyro_x,
        gyro_y=payload.gyro_y,
        gyro_z=payload.gyro_z,
        gyro_magnitude_dps=gyro_mag,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        gps_valid=payload.gps_valid,
        satellite_count=payload.satellite_count,
        battery_pct=payload.battery_pct,
        battery_voltage=payload.battery_voltage,
        is_simulated=payload.is_simulated,
        source=payload.source,
        is_anomalous=is_anomalous,
        anomaly_flags=flags,
        device_timestamp=dev_ts,
        server_timestamp=now,
    )
    db.add(rec)

    vehicle.last_seen_at = now
    vehicle.is_connected = True
    vehicle.last_speed_kmh = payload.speed_kmh
    if payload.gps_valid and payload.latitude is not None and payload.longitude is not None:
        vehicle.last_lat = payload.latitude
        vehicle.last_lng = payload.longitude

    db.commit()
    db.refresh(rec)
    return rec, False


@router.post("/ingest", status_code=status.HTTP_201_CREATED)
async def ingest_reading(
    payload: SensorReadingIngest,
    db: Session = Depends(get_db),
    auth: dict = Depends(verify_sensor_ingest_auth),
):
    if auth["auth_type"] == "device":
        vehicle = auth["vehicle"]
        if vehicle.esp32_device_id != payload.esp32_device_id:
            raise HTTPException(
                status_code=403, detail="Device API key does not match esp32_device_id"
            )
    else:
        vehicle = (
            db.query(Vehicle).filter(Vehicle.esp32_device_id == payload.esp32_device_id).first()
        )
        if not vehicle:
            raise HTTPException(status_code=404, detail="Vehicle with given esp32_device_id not found")
        user: User = auth["user"]
        if user.role == "driver":
            driver = db.query(Driver).filter(Driver.user_id == user.id).first()
            if not driver or vehicle.driver_id != driver.id:
                raise HTTPException(status_code=403, detail="Not authorized for this vehicle")

    sensor_cfg = get_config_value(db, "sensor_thresholds")
    rec, duplicate = _persist_reading(db, payload, vehicle, sensor_cfg)

    await ws_manager.broadcast(
        event="sensor_reading",
        data={
            "id": rec.id,
            "vehicle_id": vehicle.id,
            "esp32_device_id": vehicle.esp32_device_id,
            "accel_x": rec.accel_x,
            "accel_y": rec.accel_y,
            "accel_z": rec.accel_z,
            "accel_magnitude_g": rec.accel_magnitude_g,
            "gyro_x": rec.gyro_x,
            "gyro_y": rec.gyro_y,
            "gyro_z": rec.gyro_z,
            "gyro_magnitude_dps": rec.gyro_magnitude_dps,
            "speed_kmh": rec.speed_kmh,
            "latitude": rec.latitude,
            "longitude": rec.longitude,
            "battery_pct": rec.battery_pct,
            "battery_voltage": rec.battery_voltage,
            "is_anomalous": rec.is_anomalous,
            "is_simulated": rec.is_simulated,
            "server_timestamp": rec.server_timestamp.isoformat(),
        },
        roles={"admin", "responder", "driver"},
    )

    fusion_result = None
    if not duplicate and rec.is_anomalous and rec.latitude is not None and rec.longitude is not None:
        user_obj = auth["user"]
        fres = evaluate_and_create_accident(
            db,
            vehicle=vehicle,
            latitude=rec.latitude,
            longitude=rec.longitude,
            is_simulated=rec.is_simulated,
            actor_user_id=user_obj.id if user_obj else None,
            actor_role=user_obj.role if user_obj else "esp32_device",
        )
        acc = fres.get("accident")
        if fres["incident_created"] and acc is not None:
            select_best_resources_for_accident(db, acc)
            if acc.selected_ambulance_id:
                compute_and_save_route(db, accident=acc, resource_type="ambulance", resource_id=acc.selected_ambulance_id)
            if acc.selected_hospital_id:
                compute_and_save_route(db, accident=acc, resource_type="hospital", resource_id=acc.selected_hospital_id)
            await dispatch_accident_notifications(db, acc)
        fusion_result = {
            **{k: v for k, v in fres.items() if k != "accident"},
            "accident_id": acc.id if acc else None,
            "incident_code": acc.incident_code if acc else None,
        }

    return {
        "reading": SensorReadingOut.model_validate(rec),
        "duplicate_event_ignored": duplicate,
        "fusion_evaluation": fusion_result,
    }


@router.post("/ingest/batch", status_code=status.HTTP_201_CREATED)
async def ingest_batch(
    batch: SensorBatchIngest,
    db: Session = Depends(get_db),
    auth: dict = Depends(verify_sensor_ingest_auth),
):
    sensor_cfg = get_config_value(db, "sensor_thresholds")
    ingested = 0
    duplicates = 0
    for item in batch.readings:
        vehicle = db.query(Vehicle).filter(Vehicle.esp32_device_id == item.esp32_device_id).first()
        if not vehicle:
            raise HTTPException(status_code=404, detail=f"Unknown device {item.esp32_device_id}")
        if auth["auth_type"] == "device" and auth["vehicle"].id != vehicle.id:
            raise HTTPException(status_code=403, detail="Device key mismatch in batch")
        _, dup = _persist_reading(db, item, vehicle, sensor_cfg)
        if dup:
            duplicates += 1
        else:
            ingested += 1
    return {"ingested": ingested, "duplicates_ignored": duplicates}


@router.post("/simulate")
async def run_simulator(
    req: SimulatorRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = db.get(Vehicle, req.vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver or vehicle.driver_id != driver.id:
            raise HTTPException(status_code=403, detail="Access denied")

    sensor_cfg = get_config_value(db, "sensor_thresholds")
    sim_readings = generate_simulated_readings(
        esp32_device_id=vehicle.esp32_device_id,
        scenario=req.scenario,
        samples=req.samples,
        latitude=req.latitude,
        longitude=req.longitude,
    )
    saved_ids: list[int] = []
    saved_out: list[SensorReadingOut] = []
    for item in sim_readings:
        rec, _ = _persist_reading(db, item, vehicle, sensor_cfg)
        saved_ids.append(rec.id)
        saved_out.append(SensorReadingOut.model_validate(rec))

    last = sim_readings[-1]
    fres = evaluate_and_create_accident(
        db,
        vehicle=vehicle,
        latitude=last.latitude or req.latitude,
        longitude=last.longitude or req.longitude,
        sensor_reading_ids=saved_ids,
        reported_injuries=req.reported_injuries,
        notes=f"Simulated scenario: {req.scenario}",
        is_simulated=True,
        simulated_vision_score=req.vision_override_score,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
    )
    acc = fres.get("accident")
    if fres["incident_created"] and acc is not None:
        select_best_resources_for_accident(
            db, acc, actor_user_id=current_user.id, actor_role=current_user.role
        )
        if acc.selected_ambulance_id:
            compute_and_save_route(
                db, accident=acc, resource_type="ambulance", resource_id=acc.selected_ambulance_id, actor_user_id=current_user.id
            )
        if acc.selected_hospital_id:
            compute_and_save_route(
                db, accident=acc, resource_type="hospital", resource_id=acc.selected_hospital_id, actor_user_id=current_user.id
            )
        await dispatch_accident_notifications(db, acc)

    await ws_manager.broadcast(
        event="simulation_completed",
        data={
            "vehicle_id": vehicle.id,
            "scenario": req.scenario,
            "incident_created": fres["incident_created"],
            "accident_code": acc.incident_code if acc else None,
            "is_simulated": True,
        },
        roles={"admin", "responder", "driver"},
    )

    return {
        "scenario": req.scenario,
        "is_simulated": True,
        "label": "SIMULATED TELEMETRY — NOT FROM PHYSICAL ESP32 HARDWARE",
        "readings": saved_out,
        "fusion_result": {
            **{k: v for k, v in fres.items() if k != "accident"},
            "accident": AccidentOut.model_validate(acc) if acc else None,
        },
    }


@router.get("/readings", response_model=list[SensorReadingOut])
def list_readings(
    vehicle_id: Optional[int] = Query(default=None),
    anomalous_only: bool = Query(default=False),
    limit: int = Query(default=60, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(SensorReading)
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver:
            return []
        vids = [v.id for v in db.query(Vehicle).filter(Vehicle.driver_id == driver.id).all()]
        if not vids:
            return []
        q = q.filter(SensorReading.vehicle_id.in_(vids))
    if vehicle_id is not None:
        q = q.filter(SensorReading.vehicle_id == vehicle_id)
    if anomalous_only:
        q = q.filter(SensorReading.is_anomalous.is_(True))
    return q.order_by(SensorReading.server_timestamp.desc()).limit(limit).all()
