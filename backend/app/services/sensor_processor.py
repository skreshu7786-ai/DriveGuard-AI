"""MPU6050 sensor validation, magnitude calculation, and multi-sample time-window analysis."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models import SensorReading


def compute_magnitudes(
    accel_x: float, accel_y: float, accel_z: float, gyro_x: float, gyro_y: float, gyro_z: float
) -> tuple[float, float]:
    accel_mag = math.sqrt(accel_x**2 + accel_y**2 + accel_z**2)
    gyro_mag = math.sqrt(gyro_x**2 + gyro_y**2 + gyro_z**2)
    return round(accel_mag, 4), round(gyro_mag, 4)


def evaluate_reading_anomaly(
    accel_mag_g: float, gyro_mag_dps: float, thresholds: dict
) -> tuple[bool, dict]:
    warn_g = float(thresholds.get("accel_warning_g", 2.2))
    impact_g = float(thresholds.get("accel_impact_g", 3.5))
    severe_g = float(thresholds.get("accel_severe_g", 6.0))
    warn_gyro = float(thresholds.get("gyro_warning_dps", 120.0))
    rollover_gyro = float(thresholds.get("gyro_rollover_dps", 220.0))

    flags = {
        "high_accel_warning": accel_mag_g >= warn_g,
        "impact_threshold_exceeded": accel_mag_g >= impact_g,
        "severe_impact_exceeded": accel_mag_g >= severe_g,
        "gyro_warning": gyro_mag_dps >= warn_gyro,
        "rollover_risk": gyro_mag_dps >= rollover_gyro,
    }
    is_anomalous = any(flags.values())
    return is_anomalous, flags


def compute_sensor_window_score(
    db: Session,
    vehicle_id: int,
    thresholds: dict,
    reference_time: Optional[datetime] = None,
    explicit_reading_ids: Optional[list[int]] = None,
) -> dict:
    """
    Time-window based sensor evaluator designed to avoid triggering emergencies
    from a single abnormal sensor spike (e.g., pothole or phone drop).
    """
    window_sec = int(thresholds.get("window_seconds", 8))
    min_verify = int(thresholds.get("min_anomalous_samples_for_verification", 2))
    min_confirm = int(thresholds.get("min_anomalous_samples_for_confirm", 3))
    impact_g = float(thresholds.get("accel_impact_g", 3.5))
    severe_g = float(thresholds.get("accel_severe_g", 6.0))
    rollover_gyro = float(thresholds.get("gyro_rollover_dps", 220.0))

    if explicit_reading_ids:
        readings = (
            db.query(SensorReading)
            .filter(
                SensorReading.vehicle_id == vehicle_id,
                SensorReading.id.in_(explicit_reading_ids),
            )
            .order_by(SensorReading.server_timestamp.desc())
            .all()
        )
    else:
        ref = reference_time or datetime.now(timezone.utc)
        cutoff = ref - timedelta(seconds=window_sec)
        readings = (
            db.query(SensorReading)
            .filter(
                SensorReading.vehicle_id == vehicle_id,
                SensorReading.server_timestamp >= cutoff,
            )
            .order_by(SensorReading.server_timestamp.desc())
            .limit(50)
            .all()
        )

    if not readings:
        return {
            "sample_count": 0,
            "anomalous_count": 0,
            "peak_accel_g": 0.0,
            "peak_gyro_dps": 0.0,
            "speed_at_impact_kmh": 0.0,
            "sensor_score": 0.0,
            "single_spike_only": False,
            "rollover_detected": False,
            "readings": [],
        }

    anomalous = [r for r in readings if r.is_anomalous]
    peak_accel = max(r.accel_magnitude_g for r in readings)
    peak_gyro = max(r.gyro_magnitude_dps for r in readings)
    speed_at_impact = max(r.speed_kmh for r in readings)
    rollover = peak_gyro >= rollover_gyro and len(anomalous) >= 2

    # Base continuous intensity score in [0, 1]
    accel_norm = min(1.0, max(0.0, (peak_accel - 1.2) / max(severe_g - 1.2, 0.5)))
    gyro_norm = min(1.0, max(0.0, (peak_gyro - 30.0) / max(rollover_gyro - 30.0, 1.0)))
    raw_score = 0.68 * accel_norm + 0.32 * gyro_norm

    single_spike_only = len(anomalous) == 1
    if len(anomalous) == 0:
        sensor_score = round(min(0.25, raw_score * 0.4), 4)
    elif single_spike_only:
        # Dampen single-sample anomalies heavily so they NEVER auto-confirm an accident!
        sensor_score = round(min(0.35, raw_score * 0.42), 4)
    elif len(anomalous) >= min_confirm and (peak_accel >= impact_g or rollover):
        sensor_score = round(min(1.0, max(0.75, raw_score * 1.12)), 4)
    elif len(anomalous) >= min_verify:
        sensor_score = round(min(0.92, raw_score * 0.95), 4)
    else:
        sensor_score = round(raw_score * 0.7, 4)

    return {
        "sample_count": len(readings),
        "anomalous_count": len(anomalous),
        "peak_accel_g": round(peak_accel, 4),
        "peak_gyro_dps": round(peak_gyro, 4),
        "speed_at_impact_kmh": round(speed_at_impact, 2),
        "sensor_score": sensor_score,
        "single_spike_only": single_spike_only,
        "rollover_detected": rollover,
        "readings": readings,
    }
