"""Driver monitoring router: webcam frame analysis, thresholds, and history."""
from __future__ import annotations

import hashlib
import secrets
from typing import Optional

import cv2
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Driver, DriverMonitoring, SystemConfig, User, Vehicle
from app.schemas import DriverMonitoringOut, MonitoringFrameRequest
from app.security import get_current_user, require_roles
from app.services.config_service import get_config_value
from app.services.driver_monitoring import decode_base64_image, get_monitoring_engine
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/monitoring", tags=["Driver Monitoring"])


@router.get("/models-status")
def models_status(current_user: User = Depends(get_current_user)):
    _ = current_user
    return get_monitoring_engine().models_status()


@router.get("/thresholds")
def get_thresholds(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return get_config_value(db, "monitoring_thresholds")


@router.put("/thresholds")
def update_thresholds(
    thresholds: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "driver")),
):
    _ = current_user
    allowed = {
        "ear_closed_threshold",
        "mar_yawn_threshold",
        "head_yaw_threshold_deg",
        "head_pitch_threshold_deg",
        "consecutive_closed_frames_drowsy",
        "consecutive_closed_frames_critical",
        "yolo_confidence_threshold",
        "distraction_objects",
    }
    current = get_config_value(db, "monitoring_thresholds")
    for k, v in thresholds.items():
        if k in allowed:
            current[k] = v
    row = db.query(SystemConfig).filter(SystemConfig.key == "monitoring_thresholds").first()
    if row:
        row.value_json = current
        row.updated_by = current_user.id
    else:
        db.add(SystemConfig(key="monitoring_thresholds", value_json=current, updated_by=current_user.id))
    db.commit()
    return current


@router.post("/analyze-frame", response_model=DriverMonitoringOut)
async def analyze_frame(
    payload: MonitoringFrameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Resolve driver ownership
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver:
            raise HTTPException(status_code=400, detail="Driver profile not found")
    elif payload.driver_id is not None:
        driver = db.get(Driver, payload.driver_id)
        if not driver:
            raise HTTPException(status_code=404, detail="Driver not found")
    else:
        driver = db.query(Driver).first()
        if not driver:
            raise HTTPException(status_code=404, detail="No drivers available")

    vehicle_id = payload.vehicle_id
    if vehicle_id is not None:
        v = db.get(Vehicle, vehicle_id)
        if not v:
            raise HTTPException(status_code=404, detail="Vehicle not found")
    else:
        first_v = db.query(Vehicle).filter(Vehicle.driver_id == driver.id).first()
        vehicle_id = first_v.id if first_v else None

    last_rec = (
        db.query(DriverMonitoring)
        .filter(DriverMonitoring.driver_id == driver.id)
        .order_by(DriverMonitoring.created_at.desc())
        .first()
    )
    prev_closed = last_rec.consecutive_closed_frames if last_rec else 0
    thresholds = get_config_value(db, "monitoring_thresholds")

    try:
        analysis = get_monitoring_engine().analyze_frame(
            image_base64=payload.image_base64,
            previous_closed_frames=prev_closed,
            thresholds=thresholds,
            simulated_mode=payload.simulated_mode,
            simulated_ear=payload.simulated_ear,
            simulated_mar=payload.simulated_mar,
            simulated_yaw=payload.simulated_yaw,
            simulated_pitch=payload.simulated_pitch,
            simulated_roll=payload.simulated_roll,
            simulated_face_detected=payload.simulated_face_detected,
            simulated_objects=payload.simulated_objects,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved_path: Optional[str] = None
    if payload.save_evidence and payload.image_base64 and not payload.simulated_mode:
        bgr = decode_base64_image(payload.image_base64)
        ok, buf = cv2.imencode(".jpg", bgr)
        if ok:
            fname = f"mon_{driver.id}_{secrets.token_hex(6)}.jpg"
            dest = get_settings().evidence_path / fname
            dest.write_bytes(buf.tobytes())
            saved_path = fname
            _ = hashlib.sha256(buf.tobytes()).hexdigest()

    rec = DriverMonitoring(
        driver_id=driver.id,
        vehicle_id=vehicle_id,
        camera_status=analysis["camera_status"],
        face_detected=analysis["face_detected"],
        landmark_backend=analysis["landmark_backend"],
        ear_left=analysis["ear_left"],
        ear_right=analysis["ear_right"],
        ear_avg=analysis["ear_avg"],
        mar=analysis["mar"],
        left_eye_detected=analysis["left_eye_detected"],
        right_eye_detected=analysis["right_eye_detected"],
        mouth_detected=analysis["mouth_detected"],
        head_pitch=analysis["head_pitch"],
        head_yaw=analysis["head_yaw"],
        head_roll=analysis["head_roll"],
        alertness_index=analysis["alertness_index"],
        fatigue_status=analysis["fatigue_status"],
        ai_pipeline_status=analysis["ai_pipeline_status"],
        landmarks_json=analysis["landmarks_json"],
        consecutive_closed_frames=analysis["consecutive_closed_frames"],
        eye_state_label=analysis["eye_state_label"],
        eye_state_confidence=analysis["eye_state_confidence"],
        eye_model_backend=analysis["eye_model_backend"],
        drowsiness_status=analysis["drowsiness_status"],
        distraction_status=analysis["distraction_status"],
        phone_detected=analysis["phone_detected"],
        yolo_backend=analysis["yolo_backend"],
        detected_objects=analysis["detected_objects"],
        warning_message=analysis["warning_message"],
        source=analysis["source"],
        is_simulated=analysis["is_simulated"],
        frame_evidence_path=saved_path,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    if rec.warning_message:
        await ws_manager.broadcast(
            event="driver_warning",
            data={
                "driver_id": rec.driver_id,
                "vehicle_id": rec.vehicle_id,
                "drowsiness_status": rec.drowsiness_status,
                "distraction_status": rec.distraction_status,
                "ear_avg": rec.ear_avg,
                "mar": rec.mar,
                "alertness_index": rec.alertness_index,
                "fatigue_status": rec.fatigue_status,
                "ai_pipeline_status": rec.ai_pipeline_status,
                "phone_detected": rec.phone_detected,
                "warning_message": rec.warning_message,
                "is_simulated": rec.is_simulated,
                "timestamp": rec.created_at.isoformat(),
            },
            roles={"admin", "responder"},
        )
        await ws_manager.broadcast(
            event="driver_warning",
            data={
                "driver_id": rec.driver_id,
                "drowsiness_status": rec.drowsiness_status,
                "distraction_status": rec.distraction_status,
                "warning_message": rec.warning_message,
                "is_simulated": rec.is_simulated,
            },
            target_user_id=driver.user_id,
        )

    return rec


@router.get("/history", response_model=list[DriverMonitoringOut])
def monitoring_history(
    driver_id: Optional[int] = Query(default=None),
    drowsiness_status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(DriverMonitoring)
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver:
            return []
        q = q.filter(DriverMonitoring.driver_id == driver.id)
    elif driver_id is not None:
        q = q.filter(DriverMonitoring.driver_id == driver_id)

    if drowsiness_status:
        q = q.filter(DriverMonitoring.drowsiness_status == drowsiness_status)

    return q.order_by(DriverMonitoring.created_at.desc()).limit(limit).all()
