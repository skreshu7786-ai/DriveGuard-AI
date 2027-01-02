"""SQLAlchemy ORM models for all 15 normalized PostgreSQL tables."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship as orm_relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    driver_profile: Mapped[Optional["Driver"]] = orm_relationship(
        "Driver", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("role IN ('driver', 'responder', 'admin')", name="ck_users_role"),
    )


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    license_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    blood_group: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    medical_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    emergency_consent: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = orm_relationship("User", back_populates="driver_profile")
    vehicles: Mapped[list["Vehicle"]] = orm_relationship("Vehicle", back_populates="driver")
    emergency_contacts: Mapped[list["EmergencyContact"]] = orm_relationship(
        "EmergencyContact", back_populates="driver", cascade="all, delete-orphan"
    )
    monitoring_records: Mapped[list["DriverMonitoring"]] = orm_relationship(
        "DriverMonitoring", back_populates="driver"
    )


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    driver_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    plate_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    make: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    color: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    vehicle_type: Mapped[str] = mapped_column(String(32), default="sedan", nullable=False)
    esp32_device_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    api_key_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    sim_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_speed_kmh: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    driver: Mapped[Optional["Driver"]] = orm_relationship("Driver", back_populates="vehicles")
    sensor_readings: Mapped[list["SensorReading"]] = orm_relationship(
        "SensorReading", back_populates="vehicle", cascade="all, delete-orphan"
    )


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    accel_x: Mapped[float] = mapped_column(Float, nullable=False)
    accel_y: Mapped[float] = mapped_column(Float, nullable=False)
    accel_z: Mapped[float] = mapped_column(Float, nullable=False)
    accel_magnitude_g: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_x: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_y: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_z: Mapped[float] = mapped_column(Float, nullable=False)
    gyro_magnitude_dps: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    speed_kmh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    heading: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    gps_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    satellite_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    battery_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    battery_voltage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), default="esp32_rest", nullable=False)
    is_anomalous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    anomaly_flags: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    device_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    server_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    vehicle: Mapped["Vehicle"] = orm_relationship("Vehicle", back_populates="sensor_readings")

    __table_args__ = (
        Index("ix_sensor_vehicle_time", "vehicle_id", "server_timestamp"),
    )


class DriverMonitoring(Base):
    __tablename__ = "driver_monitoring"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    driver_id: Mapped[int] = mapped_column(
        ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    camera_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    face_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    landmark_backend: Mapped[str] = mapped_column(String(64), default="opencv_haar", nullable=False)
    ear_left: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ear_right: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ear_avg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mar: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    left_eye_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    right_eye_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mouth_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    head_pitch: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    head_yaw: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    head_roll: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    alertness_index: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fatigue_status: Mapped[str] = mapped_column(String(32), default="no_face", nullable=False)
    ai_pipeline_status: Mapped[str] = mapped_column(String(32), default="online", nullable=False)
    landmarks_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    consecutive_closed_frames: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    eye_state_label: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    eye_state_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eye_model_backend: Mapped[str] = mapped_column(String(64), default="none", nullable=False)
    drowsiness_status: Mapped[str] = mapped_column(String(32), default="normal", nullable=False, index=True)
    distraction_status: Mapped[str] = mapped_column(String(32), default="attentive", nullable=False, index=True)
    phone_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    yolo_backend: Mapped[str] = mapped_column(String(64), default="unavailable", nullable=False)
    detected_objects: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    warning_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="webcam", nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    frame_evidence_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    driver: Mapped["Driver"] = orm_relationship("Driver", back_populates="monitoring_records")


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), default="Hyderabad", nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    trauma_level: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    has_icu: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    has_emergency_room: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    total_beds: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    available_beds: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    specialties: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False, index=True)
    is_simulated_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint("status IN ('available', 'busy', 'unavailable')", name="ck_hospitals_status"),
        CheckConstraint("available_beds >= 0", name="ck_hospitals_beds_nonneg"),
    )


class Ambulance(Base):
    __tablename__ = "ambulances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    call_sign: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    vehicle_plate: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    hospital_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True
    )
    ambulance_type: Mapped[str] = mapped_column(String(32), default="advanced", nullable=False)
    paramedic_team: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False, index=True)
    current_accident_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_simulated_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('available', 'dispatched', 'en_route', 'on_scene', 'maintenance', 'unavailable')",
            name="ck_ambulances_status",
        ),
    )


class PoliceStation(Base):
    __tablename__ = "police_stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str] = mapped_column(String(100), default="Hyderabad", nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    jurisdiction: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    units_available: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="available", nullable=False, index=True)
    is_simulated_data: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        CheckConstraint("status IN ('available', 'busy', 'unavailable')", name="ck_police_status"),
    )


class Accident(Base):
    __tablename__ = "accidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    incident_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    driver_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="detected", nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(32), default="potential_accident", nullable=False)
    accident_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sensor_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    vision_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fusion_weights: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    peak_accel_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    peak_gyro_dps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    speed_at_impact_kmh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reported_injuries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    severity_level: Mapped[str] = mapped_column(String(16), default="low", nullable=False, index=True)
    severity_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    severity_explanation: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    severity_reviewed_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    severity_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    selected_hospital_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True
    )
    selected_ambulance_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ambulances.id", ondelete="SET NULL"), nullable=True
    )
    selected_police_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("police_stations.id", ondelete="SET NULL"), nullable=True
    )
    override_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dedup_window_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    dispatched_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    vehicle: Mapped["Vehicle"] = orm_relationship("Vehicle")
    driver: Mapped[Optional["Driver"]] = orm_relationship("Driver")
    selected_hospital: Mapped[Optional["Hospital"]] = orm_relationship("Hospital")
    selected_ambulance: Mapped[Optional["Ambulance"]] = orm_relationship("Ambulance")
    selected_police: Mapped[Optional["PoliceStation"]] = orm_relationship("PoliceStation")
    evidence: Mapped[list["AccidentEvidence"]] = orm_relationship(
        "AccidentEvidence", back_populates="accident", cascade="all, delete-orphan"
    )
    routes: Mapped[list["EmergencyRoute"]] = orm_relationship(
        "EmergencyRoute", back_populates="accident", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = orm_relationship(
        "Notification", back_populates="accident", cascade="all, delete-orphan"
    )
    history: Mapped[list["ResponseHistory"]] = orm_relationship(
        "ResponseHistory", back_populates="accident", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('detected', 'verification_required', 'confirmed', 'dispatched', "
            "'responding', 'arrived', 'resolved', 'false_alarm')",
            name="ck_accidents_status",
        ),
        CheckConstraint(
            "event_type IN ('normal', 'potential_accident', 'verification_required', "
            "'confirmed_accident', 'false_alarm')",
            name="ck_accidents_event_type",
        ),
        CheckConstraint("severity_level IN ('low', 'medium', 'high')", name="ck_accidents_severity"),
        Index("ix_accidents_vehicle_detected", "vehicle_id", "detected_at"),
    )


class AccidentEvidence(Base):
    __tablename__ = "accident_evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    accident_id: Mapped[int] = mapped_column(
        ForeignKey("accidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sha256_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    vision_prediction: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    vision_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    yolo_detections: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    accident: Mapped["Accident"] = orm_relationship("Accident", back_populates="evidence")


class EmergencyRoute(Base):
    __tablename__ = "emergency_routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    accident_id: Mapped[int] = mapped_column(
        ForeignKey("accidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[int] = mapped_column(Integer, nullable=False)
    origin_lat: Mapped[float] = mapped_column(Float, nullable=False)
    origin_lng: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lat: Mapped[float] = mapped_column(Float, nullable=False)
    dest_lng: Mapped[float] = mapped_column(Float, nullable=False)
    routing_engine: Mapped[str] = mapped_column(String(48), default="dijkstra_local", nullable=False)
    edge_weight_type: Mapped[str] = mapped_column(String(32), default="travel_time_min", nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_time_min: Mapped[float] = mapped_column(Float, nullable=False)
    is_live_traffic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    polyline_json: Mapped[list] = mapped_column(JSON, nullable=False)
    waypoints_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    accident: Mapped["Accident"] = orm_relationship("Accident", back_populates="routes")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    accident_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("accidents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    recipient_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    recipient_contact: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    external_message_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    accident: Mapped[Optional["Accident"]] = orm_relationship("Accident", back_populates="notifications")

    __table_args__ = (
        CheckConstraint(
            "channel IN ('websocket', 'in_app', 'email', 'sms')", name="ck_notifications_channel"
        ),
        CheckConstraint(
            "status IN ('pending', 'sent', 'delivered', 'failed', 'cancelled', 'unconfigured')",
            name="ck_notifications_status",
        ),
    )


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    driver_id: Mapped[int] = mapped_column(
        ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    relationship: Mapped[str] = mapped_column(String(64), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notify_sms: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_email: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    driver: Mapped["Driver"] = orm_relationship("Driver", back_populates="emergency_contacts")


class ResponseHistory(Base):
    __tablename__ = "response_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    accident_id: Mapped[int] = mapped_column(
        ForeignKey("accidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    from_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    to_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    previous_resource_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_resource_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )

    accident: Mapped["Accident"] = orm_relationship("Accident", back_populates="history")


class SystemConfig(Base):
    __tablename__ = "system_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint("key", name="uq_system_configs_key"),
    )
