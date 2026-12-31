"""Clearly-labeled ESP32 + MPU6050 + GPS telemetry scenario simulator."""
from __future__ import annotations

import random
import secrets
from datetime import datetime, timedelta, timezone

from app.schemas import SensorReadingIngest


def generate_simulated_readings(
    *,
    esp32_device_id: str,
    scenario: str,
    samples: int = 6,
    latitude: float = 17.4239,
    longitude: float = 78.4483,
) -> list[SensorReadingIngest]:
    rng = random.Random()
    now = datetime.now(timezone.utc)
    out: list[SensorReadingIngest] = []

    for i in range(samples):
        ts = now - timedelta(seconds=(samples - 1 - i))
        lat = round(latitude + i * 0.00018, 6)
        lng = round(longitude + i * 0.00014, 6)
        ax, ay, az = rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), rng.uniform(0.95, 1.05)
        gx, gy, gz = rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-6, 6)
        speed = rng.uniform(38, 52)

        if scenario == "harsh_braking":
            if i >= samples - 2:
                ax = rng.uniform(-2.6, -2.1)
                speed = max(12.0, 52.0 - (i + 1) * 8)
        elif scenario == "pothole_bump":
            if i == samples // 2:
                az = rng.uniform(2.8, 3.2)
                gy = rng.uniform(45, 75)
        elif scenario == "single_spike_false_positive":
            # Strictly ONE anomalous reading — tests time-window anti-false-alarm filter!
            if i == samples - 1:
                ax = 5.4
                ay = 2.9
                az = 1.6
                gx = 135.0
                speed = 46.0
        elif scenario == "moderate_collision":
            if i >= max(0, samples - 2):
                ax = rng.uniform(3.6, 4.4)
                ay = rng.uniform(-2.2, 2.2)
                az = rng.uniform(0.8, 1.8)
                gx = rng.uniform(90, 145)
                gy = rng.uniform(-60, 60)
                speed = 58.0 if i == samples - 2 else 8.0
        elif scenario == "severe_collision":
            if i >= max(0, samples - 3):
                ax = rng.uniform(5.8, 8.2)
                ay = rng.uniform(-4.5, 4.5)
                az = rng.uniform(1.5, 3.2)
                gx = rng.uniform(150, 230)
                gy = rng.uniform(-110, 110)
                gz = rng.uniform(-80, 80)
                speed = 86.0 if i == samples - 3 else max(0.0, 24.0 - (i - (samples - 3)) * 12)
        elif scenario == "rollover_crash":
            if i >= max(0, samples - 3):
                ax = rng.uniform(4.8, 6.9)
                ay = rng.uniform(4.0, 6.2)
                az = rng.uniform(-1.5, 0.5)
                gx = rng.uniform(210, 290)
                gy = rng.uniform(140, 210)
                gz = rng.uniform(95, 165)
                speed = 78.0 if i == samples - 3 else 4.0

        out.append(
            SensorReadingIngest(
                esp32_device_id=esp32_device_id,
                event_id=f"sim-{esp32_device_id}-{secrets.token_hex(6)}",
                accel_x=round(ax, 3),
                accel_y=round(ay, 3),
                accel_z=round(az, 3),
                gyro_x=round(gx, 2),
                gyro_y=round(gy, 2),
                gyro_z=round(gz, 2),
                latitude=lat,
                longitude=lng,
                speed_kmh=round(speed, 1),
                heading=round(rng.uniform(40, 55), 1),
                gps_valid=True,
                satellite_count=rng.randint(7, 11),
                battery_pct=round(rng.uniform(76.0, 94.0), 1),
                battery_voltage=round(rng.uniform(3.85, 4.12), 2),
                is_simulated=True,
                source="simulator",
                device_timestamp=ts,
            )
        )
    return out
