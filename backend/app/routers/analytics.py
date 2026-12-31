"""Database-computed analytics, unified dashboard overview, and CSV report download endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import Accident, Driver, DriverMonitoring, SensorReading, User, Vehicle
from app.security import get_current_user, require_roles
from app.services.analytics_service import (
    compute_analytics_summary,
    generate_accidents_csv,
    generate_monitoring_csv,
)
from app.services.driver_monitoring import get_monitoring_engine

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


def _is_connected(v: Vehicle, timeout_s: int) -> bool:
    if not v.last_seen_at:
        return False
    ts = v.last_seen_at if v.last_seen_at.tzinfo else v.last_seen_at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - ts).total_seconds() <= timeout_s


@router.get("/overview")
def dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    timeout_s = get_settings().sensor_connection_timeout_seconds
    is_driver = current_user.role == "driver"
    driver = (
        db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if is_driver
        else None
    )

    veh_q = db.query(Vehicle).options(joinedload(Vehicle.driver).joinedload(Driver.user))
    drv_q = db.query(Driver)
    acc_q = db.query(Accident).options(joinedload(Accident.vehicle))
    mon_q = db.query(DriverMonitoring)
    read_q = db.query(SensorReading)

    if is_driver:
        if driver:
            veh_q = veh_q.filter(Vehicle.driver_id == driver.id)
            drv_q = drv_q.filter(Driver.id == driver.id)
            acc_q = acc_q.filter(Accident.driver_id == driver.id)
            mon_q = mon_q.filter(DriverMonitoring.driver_id == driver.id)
            vids = [v.id for v in veh_q.all()]
            read_q = read_q.filter(SensorReading.vehicle_id.in_(vids)) if vids else read_q.filter(False)
        else:
            return {
                "totals": {
                    "total_vehicles": 0,
                    "active_drivers": 0,
                    "online_iot_devices": 0,
                    "current_emergencies": 0,
                },
                "ai_pipeline_online": get_monitoring_engine().face_landmarker is not None,
                "latest_alertness_index": None,
                "latest_monitoring": None,
                "vehicles": [],
                "active_accidents": [],
                "recent_readings": [],
                "recent_activity": [],
            }

    vehicles = veh_q.order_by(Vehicle.id.asc()).all()
    active_drivers = drv_q.filter(Driver.status == "active").count()
    online_devices = sum(1 for v in vehicles if _is_connected(v, timeout_s))
    all_accidents = acc_q.order_by(Accident.detected_at.desc()).limit(25).all()
    active_accidents = [a for a in all_accidents if a.status not in ("resolved", "false_alarm")]
    recent_mon = mon_q.order_by(DriverMonitoring.created_at.desc()).limit(10).all()
    recent_readings = read_q.order_by(SensorReading.server_timestamp.desc()).limit(30).all()

    valid_alertness = [m.alertness_index for m in recent_mon if m.alertness_index is not None]
    avg_alertness = round(sum(valid_alertness) / len(valid_alertness), 1) if valid_alertness else None

    activity = []
    for a in all_accidents[:6]:
        activity.append(
            {
                "id": f"acc-{a.id}",
                "type": "accident",
                "title": f"{a.incident_code} — {a.status.replace('_', ' ')}",
                "detail": f"{a.severity_level.upper()} severity ({round(a.accident_confidence * 100)}% conf) • {a.vehicle.plate_number if a.vehicle else 'Vehicle'}",
                "severity": "critical" if a.severity_level == "high" else ("warning" if a.severity_level == "medium" else "info"),
                "is_simulated": a.is_simulated,
                "timestamp": a.detected_at.isoformat(),
                "link": f"/incidents/{a.id}",
            }
        )
    for m in recent_mon[:6]:
        if m.warning_message or m.drowsiness_status != "normal":
            activity.append(
                {
                    "id": f"mon-{m.id}",
                    "type": "monitoring",
                    "title": f"Driver Monitoring — {m.drowsiness_status.replace('_', ' ')}",
                    "detail": m.warning_message or f"EAR {m.ear_avg if m.ear_avg is not None else 'N/A'}",
                    "severity": "critical" if m.drowsiness_status == "critical_drowsiness" or m.phone_detected else "warning",
                    "is_simulated": m.is_simulated,
                    "timestamp": m.created_at.isoformat(),
                    "link": "/monitoring",
                }
            )
    activity.sort(key=lambda x: x["timestamp"], reverse=True)

    lm = recent_mon[0] if recent_mon else None
    return {
        "totals": {
            "total_vehicles": len(vehicles),
            "active_drivers": active_drivers,
            "online_iot_devices": online_devices,
            "current_emergencies": len(active_accidents),
        },
        "ai_pipeline_online": get_monitoring_engine().face_landmarker is not None,
        "latest_alertness_index": avg_alertness,
        "latest_monitoring": (
            {
                "id": lm.id,
                "camera_status": lm.camera_status,
                "ai_pipeline_status": lm.ai_pipeline_status,
                "face_detected": lm.face_detected,
                "ear_avg": lm.ear_avg,
                "mar": lm.mar,
                "alertness_index": lm.alertness_index,
                "fatigue_status": lm.fatigue_status,
                "drowsiness_status": lm.drowsiness_status,
                "distraction_status": lm.distraction_status,
                "is_simulated": lm.is_simulated,
                "created_at": lm.created_at.isoformat(),
            }
            if lm
            else None
        ),
        "vehicles": [
            {
                "id": v.id,
                "plate_number": v.plate_number,
                "make": v.make,
                "model": v.model,
                "esp32_device_id": v.esp32_device_id,
                "driver_name": v.driver.user.full_name if v.driver and v.driver.user else None,
                "is_connected": _is_connected(v, timeout_s),
                "sim_mode": v.sim_mode,
                "last_lat": v.last_lat,
                "last_lng": v.last_lng,
                "last_speed_kmh": v.last_speed_kmh,
                "last_seen_at": v.last_seen_at.isoformat() if v.last_seen_at else None,
            }
            for v in vehicles
        ],
        "active_accidents": [
            {
                "id": a.id,
                "incident_code": a.incident_code,
                "status": a.status,
                "severity_level": a.severity_level,
                "severity_score": a.severity_score,
                "accident_confidence": a.accident_confidence,
                "latitude": a.latitude,
                "longitude": a.longitude,
                "peak_accel_g": a.peak_accel_g,
                "vehicle_plate": a.vehicle.plate_number if a.vehicle else None,
                "is_simulated": a.is_simulated,
                "detected_at": a.detected_at.isoformat(),
            }
            for a in active_accidents[:10]
        ],
        "recent_readings": [
            {
                "id": r.id,
                "vehicle_id": r.vehicle_id,
                "accel_magnitude_g": r.accel_magnitude_g,
                "gyro_magnitude_dps": r.gyro_magnitude_dps,
                "speed_kmh": r.speed_kmh,
                "is_anomalous": r.is_anomalous,
                "is_simulated": r.is_simulated,
                "server_timestamp": r.server_timestamp.isoformat(),
            }
            for r in recent_readings
        ],
        "recent_activity": activity[:10],
    }


@router.get("/summary")
def analytics_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "responder")),
):
    return compute_analytics_summary(db)


@router.get("/export/accidents.csv")
def export_accidents_csv(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "responder")),
):
    csv_data = generate_accidents_csv(db)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="driveguard_accidents_report.csv"'},
    )


@router.get("/export/monitoring.csv")
def export_monitoring_csv(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "responder")),
):
    csv_data = generate_monitoring_csv(db)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="driveguard_monitoring_report.csv"'},
    )
