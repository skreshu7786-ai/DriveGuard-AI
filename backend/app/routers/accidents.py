"""Accidents, multimodal fusion, evidence download, status workflow, and false-alarm cancellation."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.database import get_db
from app.models import (
    Accident,
    AccidentEvidence,
    Ambulance,
    Driver,
    ResponseHistory,
    User,
    Vehicle,
)
from app.schemas import (
    AccidentDetailOut,
    AccidentFusionRequest,
    AccidentOut,
    AccidentStatusUpdate,
    EvidenceOut,
    FalseAlarmCancelRequest,
)
from app.security import get_current_user, require_roles
from app.services.accident_fusion import evaluate_and_create_accident
from app.services.driver_monitoring import get_monitoring_engine
from app.services.geo_resources import select_best_resources_for_accident
from app.services.notification_service import (
    cancel_accident_for_false_alarm,
    dispatch_accident_notifications,
)
from app.services.routing_service import compute_and_save_route
from app.websocket_manager import ws_manager

router = APIRouter(prefix="/api/accidents", tags=["Accidents"])

ALLOWED_MIME_PREFIXES = ("image/jpeg", "image/png", "image/webp", "video/mp4", "video/webm")


def _check_accident_access(db: Session, user: User, acc: Accident) -> None:
    if user.role in ("admin", "responder"):
        return
    driver = db.query(Driver).filter(Driver.user_id == user.id).first()
    if not driver or acc.driver_id != driver.id:
        raise HTTPException(status_code=403, detail="Access denied")


def _serialize_accident(acc: Accident) -> AccidentOut:
    out = AccidentOut.model_validate(acc)
    if acc.vehicle:
        out.vehicle_plate = acc.vehicle.plate_number
        out.esp32_device_id = acc.vehicle.esp32_device_id
    if acc.driver:
        out.driver_blood_group = acc.driver.blood_group
        if acc.driver.user:
            out.driver_name = acc.driver.user.full_name
            out.driver_phone = acc.driver.user.phone
    return out


@router.get("", response_model=list[AccidentOut])
def list_accidents(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Accident).options(
        joinedload(Accident.vehicle),
        joinedload(Accident.driver).joinedload(Driver.user),
    )
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver:
            return []
        q = q.filter(Accident.driver_id == driver.id)
    if status_filter:
        q = q.filter(Accident.status == status_filter)
    if severity:
        q = q.filter(Accident.severity_level == severity)
    if active_only:
        q = q.filter(Accident.status.notin_(["resolved", "false_alarm"]))
    return [_serialize_accident(a) for a in q.order_by(Accident.detected_at.desc()).all()]


@router.get("/{accident_id}", response_model=AccidentDetailOut)
def get_accident(
    accident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    acc = (
        db.query(Accident)
        .options(
            joinedload(Accident.vehicle),
            joinedload(Accident.driver).joinedload(Driver.user),
            joinedload(Accident.selected_hospital),
            joinedload(Accident.selected_ambulance),
            joinedload(Accident.selected_police),
            joinedload(Accident.evidence),
            joinedload(Accident.routes),
            joinedload(Accident.notifications),
            joinedload(Accident.history),
        )
        .filter(Accident.id == accident_id)
        .first()
    )
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    _check_accident_access(db, current_user, acc)
    detail = AccidentDetailOut.model_validate(acc)
    if acc.vehicle:
        detail.vehicle_plate = acc.vehicle.plate_number
        detail.esp32_device_id = acc.vehicle.esp32_device_id
    if acc.driver:
        detail.driver_blood_group = acc.driver.blood_group
        if acc.driver.user:
            detail.driver_name = acc.driver.user.full_name
            detail.driver_phone = acc.driver.user.phone
    return detail


@router.post("/detect-fusion", status_code=status.HTTP_201_CREATED)
async def detect_fusion(
    payload: AccidentFusionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    vehicle = db.get(Vehicle, payload.vehicle_id)
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if current_user.role == "driver":
        driver = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        if not driver or vehicle.driver_id != driver.id:
            raise HTTPException(status_code=403, detail="Access denied")

    res = evaluate_and_create_accident(
        db,
        vehicle=vehicle,
        latitude=payload.latitude,
        longitude=payload.longitude,
        sensor_reading_ids=payload.sensor_reading_ids,
        image_base64=payload.image_base64,
        reported_injuries=payload.reported_injuries,
        notes=payload.notes,
        is_simulated=payload.is_simulated,
        simulated_vision_score=payload.simulated_vision_score,
        actor_user_id=current_user.id,
        actor_role=current_user.role,
    )
    acc = res.get("accident")
    if res["incident_created"] and acc is not None:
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

    return {
        **{k: v for k, v in res.items() if k != "accident"},
        "accident": AccidentOut.model_validate(acc) if acc else None,
    }


@router.patch("/{accident_id}/status", response_model=AccidentOut)
async def update_status(
    accident_id: int,
    payload: AccidentStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")

    prev = acc.status
    new_st = payload.status
    now = datetime.now(timezone.utc)
    acc.status = new_st
    if payload.notes:
        acc.notes = payload.notes

    if new_st == "confirmed":
        acc.event_type = "confirmed_accident"
        acc.verified_at = acc.verified_at or now
    elif new_st == "dispatched":
        acc.dispatched_at = acc.dispatched_at or now
        if acc.selected_ambulance_id:
            amb = db.get(Ambulance, acc.selected_ambulance_id)
            if amb:
                amb.status = "dispatched"
                amb.current_accident_id = acc.id
    elif new_st == "responding":
        if acc.selected_ambulance_id:
            amb = db.get(Ambulance, acc.selected_ambulance_id)
            if amb:
                amb.status = "en_route"
                amb.current_accident_id = acc.id
    elif new_st == "arrived":
        acc.arrived_at = acc.arrived_at or now
        if acc.selected_ambulance_id:
            amb = db.get(Ambulance, acc.selected_ambulance_id)
            if amb:
                amb.status = "on_scene"
    elif new_st in ("resolved", "false_alarm"):
        acc.resolved_at = now
        if new_st == "false_alarm":
            acc.event_type = "false_alarm"
        if acc.selected_ambulance_id:
            amb = db.get(Ambulance, acc.selected_ambulance_id)
            if amb and amb.current_accident_id == acc.id:
                amb.status = "available"
                amb.current_accident_id = None

    db.add(
        ResponseHistory(
            accident_id=acc.id,
            action="status_updated",
            from_status=prev,
            to_status=new_st,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            reason=payload.reason or f"Status transitioned from {prev} to {new_st}",
        )
    )
    db.commit()
    db.refresh(acc)

    await ws_manager.broadcast(
        event="accident_updated",
        data={"accident_id": acc.id, "incident_code": acc.incident_code, "status": acc.status},
        roles={"responder", "admin", "driver"},
    )
    return _serialize_accident(acc)


@router.post("/{accident_id}/acknowledge", response_model=AccidentOut)
async def acknowledge_accident(
    accident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = (
        db.query(Accident)
        .options(joinedload(Accident.vehicle), joinedload(Accident.driver).joinedload(Driver.user))
        .filter(Accident.id == accident_id)
        .first()
    )
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    if acc.status in ("resolved", "false_alarm"):
        raise HTTPException(status_code=400, detail=f"Cannot acknowledge incident in '{acc.status}' status")

    prev = acc.status
    now = datetime.now(timezone.utc)
    if prev in ("detected", "verification_required"):
        acc.status = "confirmed"
        acc.event_type = "confirmed_accident"
    acc.verified_at = acc.verified_at or now
    db.add(
        ResponseHistory(
            accident_id=acc.id,
            action="incident_acknowledged",
            from_status=prev,
            to_status=acc.status,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
            reason=f"Acknowledged by {current_user.full_name} ({current_user.role})",
        )
    )
    db.commit()
    db.refresh(acc)
    await ws_manager.broadcast(
        event="accident_updated",
        data={"accident_id": acc.id, "incident_code": acc.incident_code, "status": acc.status},
        roles={"responder", "admin", "driver"},
    )
    return _serialize_accident(acc)


@router.post("/{accident_id}/cancel-false-alarm")
async def cancel_false_alarm(
    accident_id: int,
    payload: FalseAlarmCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    res = await cancel_accident_for_false_alarm(
        db, acc, reason=payload.reason, actor_user_id=current_user.id, actor_role=current_user.role
    )
    return {
        "accident": AccidentOut.model_validate(res["accident"]),
        "cancelled_notifications": res["cancelled_notifications"],
    }


@router.post("/{accident_id}/evidence", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
async def upload_evidence(
    accident_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    _check_accident_access(db, current_user, acc)

    ctype = (file.content_type or "").lower()
    if not any(ctype.startswith(p) for p in ALLOWED_MIME_PREFIXES):
        raise HTTPException(status_code=400, detail="Unsupported evidence file type")

    raw = await file.read()
    settings = get_settings()
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Evidence file exceeds max allowed size")

    ext = Path(file.filename or "evidence.bin").suffix.lower()[:10]
    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".mp4", ".webm"):
        ext = ".jpg" if ctype.startswith("image/") else ".mp4"
    stored_name = f"ev_{acc.id}_{secrets.token_hex(8)}{ext}"
    dest = (settings.evidence_path / stored_name).resolve()
    dest.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()

    vis_pred, vis_conf, vis_backend = None, None, "not_run"
    yolo_dets: list[dict] = []
    if ctype.startswith("image/"):
        import cv2
        import numpy as np

        arr = np.frombuffer(raw, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is not None:
            eng = get_monitoring_engine()
            vis_pred, vis_conf, vis_backend = eng.accident_cnn.predict_bgr_image(bgr)
            yolo_dets, _ = eng.yolo.detect(bgr)

    ev = AccidentEvidence(
        accident_id=acc.id,
        evidence_type="image" if ctype.startswith("image/") else "video",
        file_path=stored_name,
        original_filename=(file.filename or stored_name)[:200],
        mime_type=ctype,
        sha256_hash=digest,
        metadata_json={"vision_backend": vis_backend, "size_bytes": len(raw)},
        vision_prediction=vis_pred,
        vision_confidence=vis_conf,
        yolo_detections=yolo_dets,
        is_simulated=acc.is_simulated,
        uploaded_by=current_user.id,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


@router.get("/{accident_id}/evidence/{evidence_id}/file")
def download_evidence_file(
    accident_id: int,
    evidence_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    _check_accident_access(db, current_user, acc)

    ev = (
        db.query(AccidentEvidence)
        .filter(AccidentEvidence.id == evidence_id, AccidentEvidence.accident_id == accident_id)
        .first()
    )
    if not ev or not ev.file_path:
        raise HTTPException(status_code=404, detail="Evidence file not found")

    base_dir = get_settings().evidence_path
    target = (base_dir / Path(ev.file_path).name).resolve()
    if base_dir not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="Evidence file missing on disk")
    return FileResponse(target, media_type=ev.mime_type or "application/octet-stream", filename=ev.original_filename or target.name)
