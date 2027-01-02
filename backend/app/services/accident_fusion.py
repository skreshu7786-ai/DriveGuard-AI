"""Multimodal sensor+vision fusion, deduplication, and incident creation."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Accident, AccidentEvidence, ResponseHistory, Vehicle
from app.services.config_service import get_config_value
from app.services.driver_monitoring import decode_base64_image, get_monitoring_engine
from app.services.sensor_processor import compute_sensor_window_score
from app.services.severity_engine import assess_preliminary_severity


def generate_incident_code() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    suffix = secrets.token_hex(2).upper()
    return f"INC-{stamp}-{suffix}"


def _classify_event(
    confidence: float, single_spike_only: bool, weights: dict
) -> tuple[str, str]:
    """
    Returns (event_type, initial_incident_status).
    Distinguishes normal, potential_accident, verification_required, confirmed_accident.
    Never triggers emergency incidents from a single isolated sensor spike without vision evidence.
    """
    pot_th = float(weights.get("potential_threshold", 0.38))
    ver_th = float(weights.get("verification_threshold", 0.55))
    conf_th = float(weights.get("confirm_threshold", 0.78))
    vision_present = bool(weights.get("vision_present", False))

    if single_spike_only:
        if not vision_present:
            return "normal", "false_alarm"
        if confidence >= ver_th:
            return "potential_accident", "detected"
        return "normal", "false_alarm"

    if confidence >= conf_th:
        return "confirmed_accident", "confirmed"
    if confidence >= ver_th:
        return "verification_required", "verification_required"
    if confidence >= pot_th:
        return "potential_accident", "detected"
    return "normal", "false_alarm"


def evaluate_and_create_accident(
    db: Session,
    *,
    vehicle: Vehicle,
    latitude: float,
    longitude: float,
    sensor_reading_ids: Optional[list[int]] = None,
    image_base64: Optional[str] = None,
    reported_injuries: int = 0,
    notes: Optional[str] = None,
    is_simulated: bool = False,
    simulated_vision_score: Optional[float] = None,
    actor_user_id: Optional[int] = None,
    actor_role: Optional[str] = None,
    force_create: bool = False,
) -> dict:
    """Runs multimodal fusion, enforces dedup window, persists evidence & incident."""
    sensor_cfg = get_config_value(db, "sensor_thresholds")
    fusion_cfg = get_config_value(db, "fusion_weights")

    window_eval = compute_sensor_window_score(
        db,
        vehicle_id=vehicle.id,
        thresholds=sensor_cfg,
        explicit_reading_ids=sensor_reading_ids,
    )
    sensor_score = window_eval["sensor_score"]

    # Vision evaluation (real CNN + YOLO when image supplied, else explicit simulated/absent)
    vision_score = 0.0
    vision_label = "none"
    vision_backend = "none"
    yolo_detections: list[dict] = []
    yolo_backend = "unavailable"
    saved_evidence_path: Optional[str] = None
    sha256_digest: Optional[str] = None

    if image_base64:
        engine = get_monitoring_engine()
        bgr = decode_base64_image(image_base64)
        vision_label, vision_score, vision_backend = engine.accident_cnn.predict_bgr_image(bgr)
        yolo_detections, yolo_backend = engine.yolo.detect(bgr)
        # Save evidence securely inside configured EVIDENCE_DIR
        settings = get_settings()
        raw_bytes = bgr.tobytes()
        import cv2

        ok, buf = cv2.imencode(".jpg", bgr)
        if ok:
            jpeg_bytes = buf.tobytes()
            sha256_digest = hashlib.sha256(jpeg_bytes).hexdigest()
            filename = f"acc_{vehicle.id}_{secrets.token_hex(8)}.jpg"
            dest = (settings.evidence_path / filename).resolve()
            dest.write_bytes(jpeg_bytes)
            saved_evidence_path = filename
    elif simulated_vision_score is not None:
        vision_score = round(float(simulated_vision_score), 4)
        vision_label = "accident" if vision_score >= 0.5 else "normal"
        vision_backend = "simulated_vision_input"

    # Weighted multimodal fusion (when camera evidence is unavailable, rebalance gracefully
    # while requiring multi-sample sensor confirmation to avoid false alarms).
    w_s = float(fusion_cfg.get("sensor_weight", 0.60))
    w_v = float(fusion_cfg.get("vision_weight", 0.40))
    has_vision = bool(image_base64 or simulated_vision_score is not None)
    if has_vision:
        denom = max(w_s + w_v, 1e-6)
        confidence = round((w_s * sensor_score + w_v * vision_score) / denom, 4)
        weights_used = {"sensor_weight": w_s, "vision_weight": w_v, "vision_present": True}
    else:
        # Sensor-only mode capped unless sustained multi-sample impact + rollover occurs
        confidence = round(sensor_score * 0.92, 4)
        weights_used = {"sensor_weight": 1.0, "vision_weight": 0.0, "vision_present": False}

    event_type, init_status = _classify_event(
        confidence=confidence,
        single_spike_only=window_eval["single_spike_only"],
        weights={**fusion_cfg, "vision_present": has_vision},
    )

    if event_type == "normal" and not force_create:
        return {
            "incident_created": False,
            "deduplicated": False,
            "event_type": "normal",
            "status": "normal",
            "accident_confidence": confidence,
            "sensor_score": sensor_score,
            "vision_score": vision_score,
            "vision_backend": vision_backend,
            "yolo_backend": yolo_backend,
            "window_summary": {
                k: v for k, v in window_eval.items() if k != "readings"
            },
            "accident": None,
            "message": (
                "Single abnormal spike filtered to prevent false alarm."
                if window_eval["single_spike_only"]
                else "Normal driving telemetry — no incident created."
            ),
        }

    # Deduplication: prevent duplicate active incidents for the same vehicle within dedup window
    dedup_window = int(sensor_cfg.get("dedup_window_seconds", 60))
    now = datetime.now(timezone.utc)
    dedup_key = f"veh{vehicle.id}:{int(now.timestamp() // max(dedup_window, 10))}"
    cutoff = now - timedelta(seconds=dedup_window)

    existing = (
        db.query(Accident)
        .filter(
            Accident.vehicle_id == vehicle.id,
            Accident.detected_at >= cutoff,
            Accident.status.notin_(["resolved", "false_alarm"]),
        )
        .order_by(Accident.detected_at.desc())
        .first()
    )
    if existing:
        return {
            "incident_created": False,
            "deduplicated": True,
            "event_type": existing.event_type,
            "status": existing.status,
            "accident_confidence": existing.accident_confidence,
            "sensor_score": existing.sensor_score,
            "vision_score": existing.vision_score,
            "vision_backend": vision_backend,
            "yolo_backend": yolo_backend,
            "window_summary": {k: v for k, v in window_eval.items() if k != "readings"},
            "accident": existing,
            "message": f"Duplicate sensor event suppressed; linked to active {existing.incident_code}.",
        }

    sev_level, sev_score, sev_explanation = assess_preliminary_severity(
        peak_accel_g=window_eval["peak_accel_g"],
        peak_gyro_dps=window_eval["peak_gyro_dps"],
        speed_at_impact_kmh=window_eval["speed_at_impact_kmh"],
        vision_score=vision_score,
        reported_injuries=reported_injuries,
        accident_confidence=confidence,
    )

    accident = Accident(
        incident_code=generate_incident_code(),
        vehicle_id=vehicle.id,
        driver_id=vehicle.driver_id,
        status=init_status,
        event_type=event_type,
        accident_confidence=confidence,
        sensor_score=sensor_score,
        vision_score=vision_score,
        fusion_weights=weights_used,
        latitude=latitude,
        longitude=longitude,
        peak_accel_g=window_eval["peak_accel_g"],
        peak_gyro_dps=window_eval["peak_gyro_dps"],
        speed_at_impact_kmh=window_eval["speed_at_impact_kmh"],
        reported_injuries=reported_injuries,
        severity_level=sev_level,
        severity_score=sev_score,
        severity_explanation=sev_explanation,
        dedup_window_key=dedup_key,
        is_simulated=is_simulated or any(r.is_simulated for r in window_eval["readings"]),
        detected_at=now,
        verified_at=now if init_status == "confirmed" else None,
        notes=notes,
    )
    db.add(accident)
    db.flush()

    # Save sensor snapshot evidence
    sensor_snapshot = [
        {
            "reading_id": r.id,
            "accel_mag_g": r.accel_magnitude_g,
            "gyro_mag_dps": r.gyro_magnitude_dps,
            "speed_kmh": r.speed_kmh,
            "is_anomalous": r.is_anomalous,
            "anomaly_flags": r.anomaly_flags,
            "timestamp": r.device_timestamp.isoformat(),
        }
        for r in window_eval["readings"][:20]
    ]
    db.add(
        AccidentEvidence(
            accident_id=accident.id,
            evidence_type="sensor_snapshot",
            metadata_json={
                "sample_count": window_eval["sample_count"],
                "anomalous_count": window_eval["anomalous_count"],
                "peak_accel_g": window_eval["peak_accel_g"],
                "peak_gyro_dps": window_eval["peak_gyro_dps"],
                "readings": sensor_snapshot,
            },
            is_simulated=accident.is_simulated,
            uploaded_by=actor_user_id,
        )
    )

    if saved_evidence_path or simulated_vision_score is not None:
        db.add(
            AccidentEvidence(
                accident_id=accident.id,
                evidence_type="image" if saved_evidence_path else "camera_frame",
                file_path=saved_evidence_path,
                original_filename=saved_evidence_path,
                mime_type="image/jpeg" if saved_evidence_path else None,
                sha256_hash=sha256_digest,
                metadata_json={"vision_backend": vision_backend, "yolo_backend": yolo_backend},
                vision_prediction=vision_label,
                vision_confidence=vision_score,
                yolo_detections=yolo_detections,
                is_simulated=accident.is_simulated or (simulated_vision_score is not None and not saved_evidence_path),
                uploaded_by=actor_user_id,
            )
        )

    db.add(
        ResponseHistory(
            accident_id=accident.id,
            action="incident_detected",
            from_status=None,
            to_status=accident.status,
            actor_user_id=actor_user_id,
            actor_role=actor_role or "system",
            reason=f"Multimodal fusion event_type={event_type} confidence={confidence:.2f}",
            details_json={
                "sensor_score": sensor_score,
                "vision_score": vision_score,
                "fusion_weights": weights_used,
                "severity_level": sev_level,
            },
        )
    )
    db.commit()
    db.refresh(accident)

    return {
        "incident_created": True,
        "deduplicated": False,
        "event_type": event_type,
        "status": accident.status,
        "accident_confidence": confidence,
        "sensor_score": sensor_score,
        "vision_score": vision_score,
        "vision_backend": vision_backend,
        "yolo_backend": yolo_backend,
        "window_summary": {k: v for k, v in window_eval.items() if k != "readings"},
        "accident": accident,
        "message": f"Created incident {accident.incident_code} ({accident.status}, preliminary severity={sev_level}).",
    }
