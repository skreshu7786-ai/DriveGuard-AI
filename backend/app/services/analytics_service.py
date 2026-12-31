"""Database-computed analytics and CSV report generation (no hardcoded metrics)."""
from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from sqlalchemy.orm import Session

from app.models import (
    Accident,
    Ambulance,
    Driver,
    DriverMonitoring,
    Hospital,
    Notification,
    PoliceStation,
    SensorReading,
    User,
    Vehicle,
)


def compute_analytics_summary(db: Session) -> dict:
    accidents = db.query(Accident).order_by(Accident.detected_at.asc()).all()
    monitoring = db.query(DriverMonitoring).order_by(DriverMonitoring.created_at.asc()).all()
    vehicles = db.query(Vehicle).all()
    readings = db.query(SensorReading).all()
    hospitals = db.query(Hospital).all()
    ambulances = db.query(Ambulance).all()
    police = db.query(PoliceStation).all()
    notifications = db.query(Notification).all()

    total_acc = len(accidents)
    false_alarms = sum(1 for a in accidents if a.status == "false_alarm")
    confirmed_or_beyond = sum(
        1 for a in accidents if a.status in ("confirmed", "dispatched", "responding", "arrived", "resolved")
    )
    active_acc = sum(1 for a in accidents if a.status not in ("resolved", "false_alarm"))

    # Severity distribution
    sev_counts = Counter(a.severity_level for a in accidents)
    status_counts = Counter(a.status for a in accidents)
    event_type_counts = Counter(a.event_type for a in accidents)

    # Trends by YYYY-MM-DD
    trend_map: dict[str, dict] = defaultdict(lambda: {"date": "", "total": 0, "high": 0, "medium": 0, "low": 0, "false_alarm": 0})
    for a in accidents:
        day = a.detected_at.strftime("%Y-%m-%d")
        bucket = trend_map[day]
        bucket["date"] = day
        bucket["total"] += 1
        bucket[a.severity_level] += 1
        if a.status == "false_alarm":
            bucket["false_alarm"] += 1
    trends = [trend_map[k] for k in sorted(trend_map.keys())]

    # Accident hotspots (grid rounded to ~1.1 km)
    hotspot_map: dict[tuple[float, float], list[Accident]] = defaultdict(list)
    for a in accidents:
        if a.status != "false_alarm":
            hotspot_map[(round(a.latitude, 2), round(a.longitude, 2))].append(a)
    hotspots = [
        {
            "latitude": lat,
            "longitude": lng,
            "count": len(items),
            "high_severity_count": sum(1 for x in items if x.severity_level == "high"),
            "incident_codes": [x.incident_code for x in items[:5]],
        }
        for (lat, lng), items in sorted(hotspot_map.items(), key=lambda kv: -len(kv[1]))
    ]

    # Response time metrics (in minutes)
    dispatch_deltas = [
        (a.dispatched_at - a.detected_at).total_seconds() / 60.0
        for a in accidents
        if a.dispatched_at and a.dispatched_at >= a.detected_at
    ]
    arrival_deltas = [
        (a.arrived_at - a.detected_at).total_seconds() / 60.0
        for a in accidents
        if a.arrived_at and a.arrived_at >= a.detected_at
    ]
    resolution_deltas = [
        (a.resolved_at - a.detected_at).total_seconds() / 60.0
        for a in accidents
        if a.resolved_at and a.resolved_at >= a.detected_at and a.status == "resolved"
    ]

    # Monitoring statistics & fatigue trends by day
    drowsy_counts = Counter(m.drowsiness_status for m in monitoring)
    distraction_counts = Counter(m.distraction_status for m in monitoring)
    phone_count = sum(1 for m in monitoring if m.phone_detected)
    fatigue_map: dict[str, dict] = defaultdict(
        lambda: {"date": "", "frames": 0, "drowsy": 0, "critical": 0, "phone": 0, "ear_vals": [], "alertness_vals": []}
    )
    for m in monitoring:
        day = m.created_at.strftime("%Y-%m-%d")
        b = fatigue_map[day]
        b["date"] = day
        b["frames"] += 1
        if m.drowsiness_status == "drowsy":
            b["drowsy"] += 1
        elif m.drowsiness_status == "critical_drowsiness":
            b["critical"] += 1
        if m.phone_detected:
            b["phone"] += 1
        if m.ear_avg is not None:
            b["ear_vals"].append(m.ear_avg)
        if m.alertness_index is not None:
            b["alertness_vals"].append(m.alertness_index)
    fatigue_trends = [
        {
            "date": fatigue_map[k]["date"],
            "frames": fatigue_map[k]["frames"],
            "drowsy": fatigue_map[k]["drowsy"],
            "critical": fatigue_map[k]["critical"],
            "phone": fatigue_map[k]["phone"],
            "avg_ear": round(sum(fatigue_map[k]["ear_vals"]) / len(fatigue_map[k]["ear_vals"]), 3)
            if fatigue_map[k]["ear_vals"]
            else None,
            "avg_alertness": round(sum(fatigue_map[k]["alertness_vals"]) / len(fatigue_map[k]["alertness_vals"]), 1)
            if fatigue_map[k]["alertness_vals"]
            else None,
        }
        for k in sorted(fatigue_map.keys())
    ]

    # Vehicle performance & IoT uptime computed strictly from DB
    readings_by_veh: dict[int, list[SensorReading]] = defaultdict(list)
    for r in readings:
        readings_by_veh[r.vehicle_id].append(r)
    accidents_by_veh = Counter(a.vehicle_id for a in accidents)
    vehicle_performance = []
    for v in vehicles:
        v_reads = readings_by_veh.get(v.id, [])
        avg_spd = round(sum(r.speed_kmh for r in v_reads) / len(v_reads), 1) if v_reads else 0.0
        max_spd = round(max((r.speed_kmh for r in v_reads), default=0.0), 1)
        peak_g = round(max((r.accel_magnitude_g for r in v_reads), default=0.0), 2)
        anoms = sum(1 for r in v_reads if r.is_anomalous)
        vehicle_performance.append(
            {
                "vehicle_id": v.id,
                "plate_number": v.plate_number,
                "esp32_device_id": v.esp32_device_id,
                "readings_count": len(v_reads),
                "anomaly_count": anoms,
                "avg_speed_kmh": avg_spd,
                "max_speed_kmh": max_spd,
                "peak_accel_g": peak_g,
                "incidents_count": accidents_by_veh.get(v.id, 0),
                "is_connected": v.is_connected,
                "sim_mode": v.sim_mode,
            }
        )

    connected_devices = sum(1 for v in vehicles if v.is_connected)
    hw_reads = sum(1 for r in readings if not r.is_simulated)
    sim_reads = sum(1 for r in readings if r.is_simulated)
    anom_reads = sum(1 for r in readings if r.is_anomalous)
    last_read_ts = max((r.server_timestamp for r in readings), default=None)
    iot_uptime = {
        "total_devices": len(vehicles),
        "connected_devices": connected_devices,
        "offline_devices": len(vehicles) - connected_devices,
        "uptime_pct": round((connected_devices / len(vehicles)) * 100.0, 1) if vehicles else 0.0,
        "hardware_readings": hw_reads,
        "simulated_readings": sim_reads,
        "anomalous_readings": anom_reads,
        "last_reading_at": last_read_ts.isoformat() if last_read_ts else None,
    }

    # Resource utilization
    amb_busy = sum(1 for a in ambulances if a.status in ("dispatched", "en_route", "on_scene"))
    total_beds = sum(h.total_beds for h in hospitals)
    avail_beds = sum(h.available_beds for h in hospitals)
    notif_status_counts = Counter(n.status for n in notifications)

    return {
        "totals": {
            "users": db.query(User).count(),
            "drivers": db.query(Driver).count(),
            "vehicles": db.query(Vehicle).count(),
            "sensor_readings": db.query(SensorReading).count(),
            "accidents": total_acc,
            "active_accidents": active_acc,
            "confirmed_incidents": confirmed_or_beyond,
            "false_alarms": false_alarms,
            "false_alarm_rate_pct": round((false_alarms / total_acc) * 100.0, 2) if total_acc else 0.0,
            "simulated_accidents": sum(1 for a in accidents if a.is_simulated),
            "monitoring_records": len(monitoring),
        },
        "severity_distribution": [
            {"level": lvl, "count": sev_counts.get(lvl, 0)} for lvl in ("low", "medium", "high")
        ],
        "status_distribution": [
            {"status": st, "count": status_counts.get(st, 0)}
            for st in (
                "detected",
                "verification_required",
                "confirmed",
                "dispatched",
                "responding",
                "arrived",
                "resolved",
                "false_alarm",
            )
        ],
        "event_type_distribution": [
            {"event_type": k, "count": v} for k, v in event_type_counts.items()
        ],
        "trends": trends,
        "hotspots": hotspots,
        "response_times_min": {
            "avg_time_to_dispatch": round(sum(dispatch_deltas) / len(dispatch_deltas), 2) if dispatch_deltas else None,
            "avg_time_to_arrival": round(sum(arrival_deltas) / len(arrival_deltas), 2) if arrival_deltas else None,
            "avg_time_to_resolve": round(sum(resolution_deltas) / len(resolution_deltas), 2) if resolution_deltas else None,
            "samples": {
                "dispatch": len(dispatch_deltas),
                "arrival": len(arrival_deltas),
                "resolve": len(resolution_deltas),
            },
        },
        "drowsiness_stats": {
            "total_frames": len(monitoring),
            "by_status": dict(drowsy_counts),
            "drowsy_events": drowsy_counts.get("drowsy", 0) + drowsy_counts.get("critical_drowsiness", 0),
        },
        "fatigue_trends": fatigue_trends,
        "vehicle_performance": vehicle_performance,
        "iot_uptime": iot_uptime,
        "distraction_stats": {
            "by_status": dict(distraction_counts),
            "phone_detected_events": phone_count,
        },
        "resource_utilization": {
            "hospitals_total": len(hospitals),
            "hospitals_available": sum(1 for h in hospitals if h.status == "available" and h.available_beds > 0),
            "hospital_bed_occupancy_pct": round(((total_beds - avail_beds) / total_beds) * 100.0, 2) if total_beds else 0.0,
            "ambulances_total": len(ambulances),
            "ambulances_available": sum(1 for a in ambulances if a.status == "available"),
            "ambulances_active": amb_busy,
            "ambulance_utilization_pct": round((amb_busy / len(ambulances)) * 100.0, 2) if ambulances else 0.0,
            "police_total": len(police),
            "police_available": sum(1 for p in police if p.status == "available" and p.units_available > 0),
        },
        "notification_stats": dict(notif_status_counts),
    }


def generate_accidents_csv(db: Session) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "incident_code",
            "status",
            "event_type",
            "severity_level",
            "severity_score",
            "accident_confidence",
            "sensor_score",
            "vision_score",
            "peak_accel_g",
            "peak_gyro_dps",
            "speed_at_impact_kmh",
            "reported_injuries",
            "latitude",
            "longitude",
            "is_simulated",
            "detected_at",
            "dispatched_at",
            "arrived_at",
            "resolved_at",
        ]
    )
    rows = db.query(Accident).order_by(Accident.detected_at.desc()).all()
    for a in rows:
        writer.writerow(
            [
                a.incident_code,
                a.status,
                a.event_type,
                a.severity_level,
                a.severity_score,
                a.accident_confidence,
                a.sensor_score,
                a.vision_score,
                a.peak_accel_g,
                a.peak_gyro_dps,
                a.speed_at_impact_kmh,
                a.reported_injuries,
                a.latitude,
                a.longitude,
                a.is_simulated,
                a.detected_at.isoformat() if a.detected_at else "",
                a.dispatched_at.isoformat() if a.dispatched_at else "",
                a.arrived_at.isoformat() if a.arrived_at else "",
                a.resolved_at.isoformat() if a.resolved_at else "",
            ]
        )
    return output.getvalue()


def generate_monitoring_csv(db: Session) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "driver_id",
            "vehicle_id",
            "camera_status",
            "ai_pipeline_status",
            "face_detected",
            "ear_left",
            "ear_right",
            "ear_avg",
            "mar",
            "head_pitch",
            "head_yaw",
            "head_roll",
            "alertness_index",
            "fatigue_status",
            "drowsiness_status",
            "distraction_status",
            "phone_detected",
            "is_simulated",
            "warning_message",
            "created_at",
        ]
    )
    rows = db.query(DriverMonitoring).order_by(DriverMonitoring.created_at.desc()).all()
    for m in rows:
        writer.writerow(
            [
                m.id,
                m.driver_id,
                m.vehicle_id or "",
                m.camera_status,
                m.ai_pipeline_status,
                m.face_detected,
                m.ear_left if m.ear_left is not None else "",
                m.ear_right if m.ear_right is not None else "",
                m.ear_avg if m.ear_avg is not None else "",
                m.mar if m.mar is not None else "",
                m.head_pitch if m.head_pitch is not None else "",
                m.head_yaw if m.head_yaw is not None else "",
                m.head_roll if m.head_roll is not None else "",
                m.alertness_index if m.alertness_index is not None else "",
                m.fatigue_status,
                m.drowsiness_status,
                m.distraction_status,
                m.phone_detected,
                m.is_simulated,
                m.warning_message or "",
                m.created_at.isoformat() if m.created_at else "",
            ]
        )
    return output.getvalue()
