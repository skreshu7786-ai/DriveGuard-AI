"""Idempotent seed data loader (all seeded entities explicitly flagged as simulated)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Accident,
    AccidentEvidence,
    Ambulance,
    Driver,
    DriverMonitoring,
    EmergencyContact,
    Hospital,
    Notification,
    PoliceStation,
    ResponseHistory,
    SensorReading,
    User,
    Vehicle,
)
from app.security import hash_device_api_key, hash_password
from app.services.config_service import ensure_default_configs
from app.services.routing_service import compute_and_save_route
from app.services.severity_engine import assess_preliminary_severity

logger = logging.getLogger(__name__)


def seed_database(db: Session) -> None:
    ensure_default_configs(db)
    settings = get_settings()

    if not settings.seed_demo_data:
        return

    now = datetime.now(timezone.utc)

    # 1. Users (admin, responder, driver accounts)
    def _ensure_user(email: str, name: str, role: str, password: str, phone: str) -> User:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                email=email,
                full_name=name,
                password_hash=hash_password(password),
                role=role,
                phone=phone,
                is_active=True,
            )
            db.add(u)
            db.flush()
        return u

    admin = _ensure_user(
        settings.default_admin_email, "System Administrator", "admin", settings.default_admin_password, "+91-40-5550-0001"
    )
    responder = _ensure_user(
        "responder@driveguard-demo.com", "Dr. Priya Nair (Dispatch)", "responder", "Responder@123!", "+91-40-5550-0102"
    )
    driver_user1 = _ensure_user(
        "driver@driveguard-demo.com", "Arjun Reddy", "driver", "Driver@123!", "+91-98480-11223"
    )
    driver_user2 = _ensure_user(
        "driver2@driveguard-demo.com", "Meera Kulkarni", "driver", "Driver@123!", "+91-98480-33445"
    )

    # 2. Drivers
    def _ensure_driver(user: User, lic: str, blood: str, notes: str) -> Driver:
        d = db.query(Driver).filter(Driver.user_id == user.id).first()
        if not d:
            d = Driver(
                user_id=user.id,
                license_number=lic,
                blood_group=blood,
                medical_notes=notes,
                status="active",
                emergency_consent=True,
            )
            db.add(d)
            db.flush()
        return d

    d1 = _ensure_driver(driver_user1, "TS09-2023-004821", "O+", "No known drug allergies")
    d2 = _ensure_driver(driver_user2, "TS07-2022-008914", "A+", "Asthma inhaler in glovebox")

    # 3. Emergency Contacts
    if db.query(EmergencyContact).count() == 0:
        db.add_all(
            [
                EmergencyContact(
                    driver_id=d1.id, name="Kavya Reddy", relationship="Spouse",
                    phone="+91-98480-99001", email="kavya@driveguard-demo.com", priority=1,
                ),
                EmergencyContact(
                    driver_id=d1.id, name="Ramesh Reddy", relationship="Father",
                    phone="+91-98480-99002", email="ramesh@driveguard-demo.com", priority=2,
                ),
                EmergencyContact(
                    driver_id=d2.id, name="Suresh Kulkarni", relationship="Brother",
                    phone="+91-98480-99003", email="suresh@driveguard-demo.com", priority=1,
                ),
            ]
        )

    # 4. Vehicles (demo API key hash for hardware simulator testing: "demo_esp32_key_001")
    def _ensure_vehicle(driver: Driver, plate: str, make: str, model: str, year: int, dev_id: str, lat: float, lng: float) -> Vehicle:
        v = db.query(Vehicle).filter(Vehicle.plate_number == plate).first()
        if not v:
            v = Vehicle(
                driver_id=driver.id,
                plate_number=plate,
                make=make,
                model=model,
                year=year,
                color="Midnight Blue",
                vehicle_type="suv" if "Creta" in model else "sedan",
                esp32_device_id=dev_id,
                api_key_hash=hash_device_api_key(f"demo_{dev_id}_key"),
                sim_mode=True,
                is_connected=True,
                last_seen_at=now,
                last_lat=lat,
                last_lng=lng,
                last_speed_kmh=42.5,
            )
            db.add(v)
            db.flush()
        return v

    v1 = _ensure_vehicle(d1, "TS09-DG-1042", "Hyundai", "Creta SX", 2024, "ESP32-HYD-001", 17.4239, 78.4583)
    v2 = _ensure_vehicle(d2, "TS07-DG-2088", "Honda", "City ZX", 2023, "ESP32-HYD-002", 17.4401, 78.3489)

    # 5. Hospitals (clearly flagged is_simulated_data=True for demo availability/beds)
    hospital_specs = [
        ("Apollo Jubilee Hills (Demo)", "HOSP-HYD-01", "Road No. 72, Jubilee Hills", 17.4158, 78.4126, "+91-40-2360-7777", 1, True, 120, 18, ["trauma", "neurology", "cardiology"], "available"),
        ("Yashoda Somajiguda (Demo)", "HOSP-HYD-02", "Raj Bhavan Rd, Somajiguda", 17.4268, 78.4576, "+91-40-4567-4567", 1, True, 150, 22, ["trauma", "orthopedics", "critical_care"], "available"),
        ("NIMS Panjagutta (Demo)", "HOSP-HYD-03", "Panjagutta Main Rd", 17.4222, 78.4519, "+91-40-2348-9000", 1, True, 200, 12, ["trauma", "emergency", "neurosurgery"], "busy"),
        ("CARE Banjara Hills (Demo)", "HOSP-HYD-04", "Road No. 1, Banjara Hills", 17.4153, 78.4480, "+91-40-6165-6565", 2, True, 100, 14, ["cardiology", "trauma"], "available"),
        ("Continental Gachibowli (Demo)", "HOSP-HYD-05", "IT Park Rd, Gachibowli", 17.4184, 78.3396, "+91-40-6700-0000", 1, True, 140, 26, ["trauma", "icu", "burns"], "available"),
        ("Gandhi General Secunderabad (Demo)", "HOSP-HYD-06", "Musheerabad", 17.4239, 78.5037, "+91-40-2750-5566", 1, True, 260, 31, ["trauma", "general_er"], "available"),
        ("KIMS Secunderabad (Demo)", "HOSP-HYD-07", "Minister Rd, Secunderabad", 17.4366, 78.4847, "+91-40-4488-5000", 1, True, 180, 0, ["trauma", "cardiology"], "unavailable"),
    ]
    hospitals: list[Hospital] = []
    for name, code, addr, lat, lng, phone, trauma, icu, total, avail, specs, status in hospital_specs:
        h = db.query(Hospital).filter(Hospital.code == code).first()
        if not h:
            h = Hospital(
                name=name, code=code, address=addr, city="Hyderabad",
                latitude=lat, longitude=lng, phone=phone, email=f"{code.lower()}@driveguard-demo.com",
                trauma_level=trauma, has_icu=icu, has_emergency_room=True,
                total_beds=total, available_beds=avail, specialties=specs,
                status=status, is_simulated_data=True,
            )
            db.add(h)
            db.flush()
        hospitals.append(h)

    # 6. Ambulances
    amb_specs = [
        ("AMB-108-A1", "TS09-EA-1081", hospitals[1].id, "icu", "Team Alpha (2 EMT + MD)", "+91-40-1080-001", 17.4280, 78.4550, "available"),
        ("AMB-108-B2", "TS09-EA-1082", hospitals[0].id, "advanced", "Team Bravo (2 EMT)", "+91-40-1080-002", 17.4210, 78.4200, "available"),
        ("AMB-108-C3", "TS09-EA-1083", hospitals[4].id, "icu", "Team Charlie (ICU Unit)", "+91-40-1080-003", 17.4420, 78.3740, "available"),
        ("AMB-108-D4", "TS09-EA-1084", hospitals[5].id, "basic", "Team Delta (BLS)", "+91-40-1080-004", 17.4340, 78.4960, "available"),
        ("AMB-108-M5", "TS09-EA-1085", hospitals[3].id, "advanced", "Team Echo (Maintenance)", "+91-40-1080-005", 17.4126, 78.4481, "maintenance"),
    ]
    ambulances: list[Ambulance] = []
    for cs, plate, hid, atype, team, phone, lat, lng, st in amb_specs:
        a = db.query(Ambulance).filter(Ambulance.call_sign == cs).first()
        if not a:
            a = Ambulance(
                call_sign=cs, vehicle_plate=plate, hospital_id=hid, ambulance_type=atype,
                paramedic_team=team, phone=phone, latitude=lat, longitude=lng,
                status=st, is_simulated_data=True,
            )
            db.add(a)
            db.flush()
        ambulances.append(a)

    # 7. Police Stations
    pol_specs = [
        ("Panjagutta Traffic PS (Demo)", "PS-HYD-01", "Panjagutta Circle", 17.4271, 78.4489, "+91-40-2785-3535", "Central Zone", 4, "available"),
        ("Jubilee Hills PS (Demo)", "PS-HYD-02", "Road No. 36, Jubilee Hills", 17.4301, 78.4068, "+91-40-2785-3520", "West Zone", 3, "available"),
        ("Madhapur Traffic PS (Demo)", "PS-HYD-03", "HITEC City Rd", 17.4483, 78.3915, "+91-40-2785-3555", "Cyberabad", 5, "available"),
        ("Secunderabad PS (Demo)", "PS-HYD-04", "Station Rd, Secunderabad", 17.4408, 78.4970, "+91-40-2785-3600", "North Zone", 2, "available"),
        ("Banjara Hills PS (Demo)", "PS-HYD-05", "Road No. 12, Banjara Hills", 17.4132, 78.4470, "+91-40-2785-3511", "Central Zone", 0, "busy"),
    ]
    police_list: list[PoliceStation] = []
    for name, code, addr, lat, lng, phone, jur, units, st in pol_specs:
        p = db.query(PoliceStation).filter(PoliceStation.code == code).first()
        if not p:
            p = PoliceStation(
                name=name, code=code, address=addr, city="Hyderabad",
                latitude=lat, longitude=lng, phone=phone, jurisdiction=jur,
                units_available=units, status=st, is_simulated_data=True,
            )
            db.add(p)
            db.flush()
        police_list.append(p)

    # 8. Seed initial historical sensor readings, monitoring records, and sample incidents
    if db.query(SensorReading).count() == 0:
        for i in range(12):
            ts = now - timedelta(minutes=(12 - i))
            db.add(
                SensorReading(
                    vehicle_id=v1.id,
                    event_id=f"seed-v1-{i}",
                    accel_x=0.05, accel_y=-0.03, accel_z=0.99, accel_magnitude_g=0.992,
                    gyro_x=1.2, gyro_y=-0.8, gyro_z=2.1, gyro_magnitude_dps=2.55,
                    latitude=17.4200 + i * 0.0004, longitude=78.4520 + i * 0.0005,
                    speed_kmh=41.0 + (i % 4) * 2.5, heading=48.0,
                    gps_valid=True, satellite_count=9, is_simulated=True,
                    source="simulator", is_anomalous=False,
                    anomaly_flags={"high_accel_warning": False, "impact_threshold_exceeded": False},
                    device_timestamp=ts, server_timestamp=ts,
                )
            )

    if db.query(DriverMonitoring).count() == 0:
        samples = [
            (d1.id, v1.id, True, 0.31, 0.16, 0, "open", "normal", "alert", "attentive", False, 96.0, 2.1, -1.4, 0.5, None, 25),
            (d1.id, v1.id, True, 0.29, 0.18, 0, "open", "normal", "alert", "attentive", False, 93.0, -1.2, 3.2, -0.8, None, 20),
            (d1.id, v1.id, True, 0.19, 0.24, 3, "closed", "drowsy", "fatigued", "attentive", False, 41.5, 6.4, -2.1, 1.8, "Drowsiness warning: Prolonged eye closure.", 15),
            (d2.id, v2.id, True, 0.28, 0.19, 0, "open", "normal", "mild_fatigue", "phone_detected", True, 64.0, 12.5, 14.0, -3.2, "Driver distraction detected: mobile phone.", 10),
            (d1.id, v1.id, False, None, None, 0, "unknown", "face_not_detected", "no_face", "unknown", False, None, None, None, None, "NO FACE: Driver face not detected.", 5),
        ]
        for did, vid, fd, ear, mar, cf, es, ds, fat, dist, ph, alrt, pitch, yaw, roll, msg, mins_ago in samples:
            db.add(
                DriverMonitoring(
                    driver_id=did, vehicle_id=vid, camera_status="simulated",
                    ai_pipeline_status="simulated",
                    face_detected=fd,
                    left_eye_detected=fd, right_eye_detected=fd, mouth_detected=fd,
                    landmark_backend="simulated_input",
                    ear_left=ear, ear_right=ear, ear_avg=ear, mar=mar,
                    head_pitch=pitch, head_yaw=yaw, head_roll=roll,
                    alertness_index=alrt, fatigue_status=fat,
                    consecutive_closed_frames=cf,
                    eye_state_label=es, eye_state_confidence=0.86 if fd else 0.0,
                    eye_model_backend="simulated_input", drowsiness_status=ds,
                    distraction_status=dist, phone_detected=ph, yolo_backend="simulated_input",
                    detected_objects=[{"label": "cell phone", "confidence": 0.91, "source": "simulated_input"}] if ph else [],
                    warning_message=msg, source="simulator", is_simulated=True,
                    created_at=now - timedelta(minutes=mins_ago),
                )
            )

    if db.query(Accident).count() == 0:
        # Incident 1: High-severity active verification_required (simulated)
        sev1, score1, exp1 = assess_preliminary_severity(
            peak_accel_g=6.8, peak_gyro_dps=235.0, speed_at_impact_kmh=78.0,
            vision_score=0.72, reported_injuries=1, accident_confidence=0.81,
        )
        inc1 = Accident(
            incident_code="INC-DEMO-0001", vehicle_id=v1.id, driver_id=d1.id,
            status="verification_required", event_type="verification_required",
            accident_confidence=0.81, sensor_score=0.87, vision_score=0.72,
            fusion_weights={"sensor_weight": 0.6, "vision_weight": 0.4, "vision_present": True},
            latitude=17.4239, longitude=78.4583, peak_accel_g=6.8, peak_gyro_dps=235.0,
            speed_at_impact_kmh=78.0, reported_injuries=1,
            severity_level=sev1, severity_score=score1, severity_explanation=exp1,
            selected_hospital_id=hospitals[1].id, selected_ambulance_id=ambulances[0].id,
            selected_police_id=police_list[0].id, is_simulated=True,
            detected_at=now - timedelta(minutes=18), notes="Seeded simulated collision near Somajiguda Circle.",
        )
        db.add(inc1)
        db.flush()

        # Incident 2: Medium-severity resolved (simulated historical)
        sev2, score2, exp2 = assess_preliminary_severity(
            peak_accel_g=4.3, peak_gyro_dps=132.0, speed_at_impact_kmh=52.0,
            vision_score=0.48, reported_injuries=0, accident_confidence=0.62,
        )
        inc2 = Accident(
            incident_code="INC-DEMO-0002", vehicle_id=v2.id, driver_id=d2.id,
            status="resolved", event_type="confirmed_accident",
            accident_confidence=0.62, sensor_score=0.71, vision_score=0.48,
            fusion_weights={"sensor_weight": 0.6, "vision_weight": 0.4, "vision_present": True},
            latitude=17.4401, longitude=78.3489, peak_accel_g=4.3, peak_gyro_dps=132.0,
            speed_at_impact_kmh=52.0, reported_injuries=0,
            severity_level=sev2, severity_score=score2, severity_explanation=exp2,
            selected_hospital_id=hospitals[4].id, selected_ambulance_id=ambulances[2].id,
            selected_police_id=police_list[2].id, is_simulated=True,
            detected_at=now - timedelta(days=2, hours=3),
            verified_at=now - timedelta(days=2, hours=2, minutes=57),
            dispatched_at=now - timedelta(days=2, hours=2, minutes=55),
            arrived_at=now - timedelta(days=2, hours=2, minutes=44),
            resolved_at=now - timedelta(days=2, hours=2, minutes=10),
            notes="Seeded simulated resolved incident near Gachibowli.",
        )
        db.add(inc2)
        db.flush()

        # Incident 3: False alarm (simulated historical pothole cancelled by responder)
        sev3, score3, exp3 = assess_preliminary_severity(
            peak_accel_g=3.6, peak_gyro_dps=85.0, speed_at_impact_kmh=44.0,
            vision_score=0.0, reported_injuries=0, accident_confidence=0.42,
        )
        inc3 = Accident(
            incident_code="INC-DEMO-0003", vehicle_id=v1.id, driver_id=d1.id,
            status="false_alarm", event_type="false_alarm",
            accident_confidence=0.42, sensor_score=0.45, vision_score=0.0,
            fusion_weights={"sensor_weight": 1.0, "vision_weight": 0.0, "vision_present": False},
            latitude=17.4312, longitude=78.4071, peak_accel_g=3.6, peak_gyro_dps=85.0,
            speed_at_impact_kmh=44.0, reported_injuries=0,
            severity_level=sev3, severity_score=score3, severity_explanation=exp3,
            is_simulated=True,
            detected_at=now - timedelta(days=1, hours=5),
            resolved_at=now - timedelta(days=1, hours=4, minutes=56),
            notes="Seeded simulated false alarm (pothole hit).",
        )
        db.add(inc3)
        db.flush()

        for inc in (inc1, inc2, inc3):
            db.add(
                AccidentEvidence(
                    accident_id=inc.id,
                    evidence_type="sensor_snapshot",
                    metadata_json={"peak_accel_g": inc.peak_accel_g, "peak_gyro_dps": inc.peak_gyro_dps, "seeded": True},
                    is_simulated=True,
                    uploaded_by=admin.id,
                )
            )
            db.add(
                ResponseHistory(
                    accident_id=inc.id,
                    action="incident_detected",
                    from_status=None,
                    to_status="verification_required" if inc == inc1 else "detected",
                    actor_user_id=admin.id,
                    actor_role="system",
                    reason="Seeded simulated incident for demonstration.",
                )
            )
        db.add(
            Notification(
                accident_id=inc1.id,
                recipient_user_id=responder.id,
                recipient_contact=responder.email,
                channel="in_app",
                status="delivered",
                subject="[SIMULATED] Emergency Alert: INC-DEMO-0001 (HIGH)",
                payload_json={
                    "incident_code": inc1.incident_code,
                    "preliminary_severity": "high",
                    "latitude": inc1.latitude,
                    "longitude": inc1.longitude,
                    "is_simulated": True,
                },
                sent_at=inc1.detected_at,
            )
        )
        db.add(
            Notification(
                accident_id=inc1.id,
                recipient_contact="+91-98480-99001",
                channel="sms",
                status="unconfigured",
                subject="[SIMULATED] Emergency Alert: INC-DEMO-0001 (HIGH)",
                payload_json={"incident_code": inc1.incident_code, "is_simulated": True},
                error_message="SMS gateway credentials not configured; not delivered.",
            )
        )
        db.commit()

        compute_and_save_route(
            db, accident=inc1, resource_type="ambulance", resource_id=ambulances[0].id, actor_user_id=responder.id
        )
        compute_and_save_route(
            db, accident=inc1, resource_type="hospital", resource_id=hospitals[1].id, actor_user_id=responder.id
        )

    db.commit()
    logger.info("Database seeding completed (all demo records explicitly marked simulated).")
