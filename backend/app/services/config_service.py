"""Persisted configurable thresholds, fusion weights, and retention settings."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import SystemConfig

DEFAULT_CONFIGS: dict[str, dict] = {
    "monitoring_thresholds": {
        "ear_closed_threshold": 0.22,
        "mar_yawn_threshold": 0.60,
        "head_yaw_threshold_deg": 28.0,
        "head_pitch_threshold_deg": 22.0,
        "consecutive_closed_frames_drowsy": 3,
        "consecutive_closed_frames_critical": 6,
        "yolo_confidence_threshold": 0.35,
        "distraction_objects": ["cell phone"],
    },
    "sensor_thresholds": {
        "accel_warning_g": 2.2,
        "accel_impact_g": 3.5,
        "accel_severe_g": 6.0,
        "gyro_warning_dps": 120.0,
        "gyro_rollover_dps": 220.0,
        "window_seconds": 8,
        "min_anomalous_samples_for_verification": 2,
        "min_anomalous_samples_for_confirm": 3,
        "dedup_window_seconds": 60,
    },
    "fusion_weights": {
        "sensor_weight": 0.60,
        "vision_weight": 0.40,
        "potential_threshold": 0.38,
        "verification_threshold": 0.55,
        "confirm_threshold": 0.78,
    },
    "data_retention": {
        "sensor_readings_days": 90,
        "monitoring_records_days": 30,
        "evidence_days": 180,
    },
    "geofences": {
        "zones": [
            {
                "id": "geo-hyd-central",
                "name": "Hyderabad Central Operations Zone",
                "latitude": 17.4239,
                "longitude": 78.4583,
                "radius_km": 12.0,
                "enabled": True,
                "description": "Primary fleet corridor covering Jubilee Hills, Banjara Hills, Somajiguda & Secunderabad.",
            },
            {
                "id": "geo-hyd-west",
                "name": "Gachibowli / HITEC Tech Corridor",
                "latitude": 17.4401,
                "longitude": 78.3489,
                "radius_km": 8.0,
                "enabled": True,
                "description": "Outer Ring Road & IT corridor response zone.",
            },
        ]
    },
}

CONFIG_DESCRIPTIONS: dict[str, str] = {
    "monitoring_thresholds": "EAR, MAR, head pose, and frame-count thresholds for drowsiness and YOLO distraction detection.",
    "sensor_thresholds": "MPU6050 accelerometer/gyroscope thresholds and multi-sample time-window rules.",
    "fusion_weights": "Multimodal sensor/vision fusion weights and decision thresholds.",
    "data_retention": "Data retention policy horizons (in days) for privacy cleanup jobs.",
    "geofences": "Circular geofence zones evaluated against live vehicle GPS coordinates.",
}


def get_config_value(db: Session, key: str) -> dict:
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    defaults = DEFAULT_CONFIGS.get(key, {})
    if not row:
        return dict(defaults)
    merged = dict(defaults)
    merged.update(row.value_json or {})
    return merged


def ensure_default_configs(db: Session) -> None:
    for key, val in DEFAULT_CONFIGS.items():
        if not db.query(SystemConfig).filter(SystemConfig.key == key).first():
            db.add(
                SystemConfig(
                    key=key,
                    value_json=val,
                    description=CONFIG_DESCRIPTIONS.get(key),
                )
            )
    db.commit()
