"""
Standalone CLI ESP32/MPU6050/GPS Hardware Simulator
===================================================
Sends real authenticated HTTP POST requests to /api/sensors/ingest using the
exact same JSON contract and X-Device-Key header as the physical ESP32 firmware.
All payloads are explicitly marked "is_simulated": true.
"""
from __future__ import annotations

import argparse
import random
import secrets
import time
from datetime import datetime, timezone

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="DriveGuard ESP32 Telemetry Simulator")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/api/sensors/ingest")
    parser.add_argument("--device-id", default="ESP32-HYD-001")
    parser.add_argument("--device-key", default="demo_ESP32-HYD-001_key")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--crash-at", type=int, default=0, help="1-based sample index to trigger 3-frame crash burst")
    args = parser.parse_args()

    lat, lng = 17.4239, 78.4583
    headers = {"X-Device-Key": args.device_key, "Content-Type": "application/json"}

    with httpx.Client(timeout=10.0) as client:
        for i in range(1, args.count + 1):
            in_crash = args.crash_at > 0 and args.crash_at <= i < args.crash_at + 3
            if in_crash:
                ax, ay, az = random.uniform(5.2, 7.8), random.uniform(-3.8, 3.8), random.uniform(1.0, 2.6)
                gx, gy, gz = random.uniform(160, 240), random.uniform(-90, 90), random.uniform(-60, 60)
                speed = 72.0 if i == args.crash_at else 10.0
            else:
                ax, ay, az = random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(0.95, 1.05)
                gx, gy, gz = random.uniform(-5, 5), random.uniform(-5, 5), random.uniform(-5, 5)
                speed = random.uniform(40, 54)
            lat += 0.00018
            lng += 0.00014

            payload = {
                "esp32_device_id": args.device_id,
                "event_id": f"cli-sim-{secrets.token_hex(6)}",
                "accel_x": round(ax, 3),
                "accel_y": round(ay, 3),
                "accel_z": round(az, 3),
                "gyro_x": round(gx, 2),
                "gyro_y": round(gy, 2),
                "gyro_z": round(gz, 2),
                "latitude": round(lat, 6),
                "longitude": round(lng, 6),
                "speed_kmh": round(speed, 1),
                "gps_valid": True,
                "satellite_count": 9,
                "is_simulated": True,
                "source": "simulator",
                "device_timestamp": datetime.now(timezone.utc).isoformat(),
            }
            resp = client.post(args.api_url, json=payload, headers=headers)
            print(f"[{i}/{args.count}] SIMULATED crash={in_crash} -> HTTP {resp.status_code}: {resp.text[:160]}")
            if i < args.count:
                time.sleep(args.interval)


if __name__ == "__main__":
    main()
