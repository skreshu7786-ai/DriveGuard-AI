"""Initial schema with all 15 normalized tables for DriveGuard AI-IoT.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-21
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('driver', 'responder', 'admin')", name="ck_users_role"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "drivers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("license_number", sa.String(64), nullable=False, unique=True),
        sa.Column("blood_group", sa.String(10), nullable=True),
        sa.Column("medical_notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("emergency_consent", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_drivers_license_number", "drivers", ["license_number"], unique=True)

    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("plate_number", sa.String(32), nullable=False, unique=True),
        sa.Column("make", sa.String(64), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("color", sa.String(32), nullable=True),
        sa.Column("vehicle_type", sa.String(32), nullable=False, server_default="sedan"),
        sa.Column("esp32_device_id", sa.String(64), nullable=False, unique=True),
        sa.Column("api_key_hash", sa.String(128), nullable=True),
        sa.Column("sim_mode", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_connected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_lat", sa.Float(), nullable=True),
        sa.Column("last_lng", sa.Float(), nullable=True),
        sa.Column("last_speed_kmh", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_vehicles_driver_id", "vehicles", ["driver_id"])
    op.create_index("ix_vehicles_plate_number", "vehicles", ["plate_number"], unique=True)
    op.create_index("ix_vehicles_esp32_device_id", "vehicles", ["esp32_device_id"], unique=True)

    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_id", sa.String(128), nullable=True, unique=True),
        sa.Column("accel_x", sa.Float(), nullable=False),
        sa.Column("accel_y", sa.Float(), nullable=False),
        sa.Column("accel_z", sa.Float(), nullable=False),
        sa.Column("accel_magnitude_g", sa.Float(), nullable=False),
        sa.Column("gyro_x", sa.Float(), nullable=False),
        sa.Column("gyro_y", sa.Float(), nullable=False),
        sa.Column("gyro_z", sa.Float(), nullable=False),
        sa.Column("gyro_magnitude_dps", sa.Float(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("speed_kmh", sa.Float(), nullable=False, server_default="0"),
        sa.Column("heading", sa.Float(), nullable=True),
        sa.Column("gps_valid", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("satellite_count", sa.Integer(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("source", sa.String(32), nullable=False, server_default="esp32_rest"),
        sa.Column("is_anomalous", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("anomaly_flags", sa.JSON(), nullable=True),
        sa.Column("device_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("server_timestamp", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sensor_vehicle_time", "sensor_readings", ["vehicle_id", "server_timestamp"])
    op.create_index("ix_sensor_readings_is_anomalous", "sensor_readings", ["is_anomalous"])
    op.create_index("ix_sensor_readings_is_simulated", "sensor_readings", ["is_simulated"])

    op.create_table(
        "driver_monitoring",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("camera_status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("face_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("landmark_backend", sa.String(64), nullable=False, server_default="opencv_haar"),
        sa.Column("ear_left", sa.Float(), nullable=True),
        sa.Column("ear_right", sa.Float(), nullable=True),
        sa.Column("ear_avg", sa.Float(), nullable=True),
        sa.Column("consecutive_closed_frames", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("eye_state_label", sa.String(32), nullable=False, server_default="unknown"),
        sa.Column("eye_state_confidence", sa.Float(), nullable=True),
        sa.Column("eye_model_backend", sa.String(64), nullable=False, server_default="none"),
        sa.Column("drowsiness_status", sa.String(32), nullable=False, server_default="normal"),
        sa.Column("distraction_status", sa.String(32), nullable=False, server_default="attentive"),
        sa.Column("phone_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("yolo_backend", sa.String(64), nullable=False, server_default="unavailable"),
        sa.Column("detected_objects", sa.JSON(), nullable=True),
        sa.Column("warning_message", sa.Text(), nullable=True),
        sa.Column("source", sa.String(32), nullable=False, server_default="webcam"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("frame_evidence_path", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_driver_monitoring_driver_id", "driver_monitoring", ["driver_id"])
    op.create_index("ix_driver_monitoring_drowsiness_status", "driver_monitoring", ["drowsiness_status"])
    op.create_index("ix_driver_monitoring_distraction_status", "driver_monitoring", ["distraction_status"])
    op.create_index("ix_driver_monitoring_created_at", "driver_monitoring", ["created_at"])

    op.create_table(
        "hospitals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("address", sa.String(255), nullable=False),
        sa.Column("city", sa.String(100), nullable=False, server_default="Hyderabad"),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("email", sa.String(150), nullable=True),
        sa.Column("trauma_level", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("has_icu", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("has_emergency_room", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("total_beds", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("available_beds", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("specialties", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="available"),
        sa.Column("is_simulated_data", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('available', 'busy', 'unavailable')", name="ck_hospitals_status"),
        sa.CheckConstraint("available_beds >= 0", name="ck_hospitals_beds_nonneg"),
    )
    op.create_index("ix_hospitals_status", "hospitals", ["status"])

    op.create_table(
        "ambulances",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("call_sign", sa.String(40), nullable=False, unique=True),
        sa.Column("vehicle_plate", sa.String(32), nullable=False, unique=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("ambulance_type", sa.String(32), nullable=False, server_default="advanced"),
        sa.Column("paramedic_team", sa.String(160), nullable=True),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="available"),
        sa.Column("current_accident_id", sa.Integer(), nullable=True),
        sa.Column("is_simulated_data", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('available', 'dispatched', 'en_route', 'on_scene', 'maintenance', 'unavailable')",
            name="ck_ambulances_status",
        ),
    )
    op.create_index("ix_ambulances_status", "ambulances", ["status"])

    op.create_table(
        "police_stations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("address", sa.String(255), nullable=False),
        sa.Column("city", sa.String(100), nullable=False, server_default="Hyderabad"),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("jurisdiction", sa.String(120), nullable=True),
        sa.Column("units_available", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("status", sa.String(32), nullable=False, server_default="available"),
        sa.Column("is_simulated_data", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('available', 'busy', 'unavailable')", name="ck_police_status"),
    )
    op.create_index("ix_police_stations_status", "police_stations", ["status"])

    op.create_table(
        "accidents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("incident_code", sa.String(40), nullable=False, unique=True),
        sa.Column("vehicle_id", sa.Integer(), sa.ForeignKey("vehicles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="detected"),
        sa.Column("event_type", sa.String(32), nullable=False, server_default="potential_accident"),
        sa.Column("accident_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("sensor_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("vision_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fusion_weights", sa.JSON(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("peak_accel_g", sa.Float(), nullable=False, server_default="0"),
        sa.Column("peak_gyro_dps", sa.Float(), nullable=False, server_default="0"),
        sa.Column("speed_at_impact_kmh", sa.Float(), nullable=False, server_default="0"),
        sa.Column("reported_injuries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("severity_level", sa.String(16), nullable=False, server_default="low"),
        sa.Column("severity_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("severity_explanation", sa.JSON(), nullable=True),
        sa.Column("severity_reviewed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("severity_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("selected_hospital_id", sa.Integer(), sa.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("selected_ambulance_id", sa.Integer(), sa.ForeignKey("ambulances.id", ondelete="SET NULL"), nullable=True),
        sa.Column("selected_police_id", sa.Integer(), sa.ForeignKey("police_stations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("override_reason", sa.Text(), nullable=True),
        sa.Column("dedup_window_key", sa.String(128), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("arrived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('detected', 'verification_required', 'confirmed', 'dispatched', "
            "'responding', 'arrived', 'resolved', 'false_alarm')",
            name="ck_accidents_status",
        ),
        sa.CheckConstraint(
            "event_type IN ('normal', 'potential_accident', 'verification_required', "
            "'confirmed_accident', 'false_alarm')",
            name="ck_accidents_event_type",
        ),
        sa.CheckConstraint("severity_level IN ('low', 'medium', 'high')", name="ck_accidents_severity"),
    )
    op.create_index("ix_accidents_vehicle_detected", "accidents", ["vehicle_id", "detected_at"])
    op.create_index("ix_accidents_status", "accidents", ["status"])
    op.create_index("ix_accidents_severity_level", "accidents", ["severity_level"])
    op.create_index("ix_accidents_dedup_window_key", "accidents", ["dedup_window_key"])

    op.create_table(
        "accident_evidence",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("accident_id", sa.Integer(), sa.ForeignKey("accidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_type", sa.String(32), nullable=False),
        sa.Column("file_path", sa.String(512), nullable=True),
        sa.Column("original_filename", sa.String(255), nullable=True),
        sa.Column("mime_type", sa.String(100), nullable=True),
        sa.Column("sha256_hash", sa.String(64), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("vision_prediction", sa.String(64), nullable=True),
        sa.Column("vision_confidence", sa.Float(), nullable=True),
        sa.Column("yolo_detections", sa.JSON(), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_accident_evidence_accident_id", "accident_evidence", ["accident_id"])

    op.create_table(
        "emergency_routes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("accident_id", sa.Integer(), sa.ForeignKey("accidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resource_type", sa.String(32), nullable=False),
        sa.Column("resource_id", sa.Integer(), nullable=False),
        sa.Column("origin_lat", sa.Float(), nullable=False),
        sa.Column("origin_lng", sa.Float(), nullable=False),
        sa.Column("dest_lat", sa.Float(), nullable=False),
        sa.Column("dest_lng", sa.Float(), nullable=False),
        sa.Column("routing_engine", sa.String(48), nullable=False, server_default="dijkstra_local"),
        sa.Column("edge_weight_type", sa.String(32), nullable=False, server_default="travel_time_min"),
        sa.Column("distance_km", sa.Float(), nullable=False),
        sa.Column("estimated_time_min", sa.Float(), nullable=False),
        sa.Column("is_live_traffic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.Column("polyline_json", sa.JSON(), nullable=False),
        sa.Column("waypoints_json", sa.JSON(), nullable=True),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_emergency_routes_accident_id", "emergency_routes", ["accident_id"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("accident_id", sa.Integer(), sa.ForeignKey("accidents.id", ondelete="CASCADE"), nullable=True),
        sa.Column("recipient_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recipient_contact", sa.String(160), nullable=True),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("external_message_id", sa.String(160), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("cancellation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("channel IN ('websocket', 'in_app', 'email', 'sms')", name="ck_notifications_channel"),
        sa.CheckConstraint(
            "status IN ('pending', 'sent', 'delivered', 'failed', 'cancelled', 'unconfigured')",
            name="ck_notifications_status",
        ),
    )
    op.create_index("ix_notifications_accident_id", "notifications", ["accident_id"])
    op.create_index("ix_notifications_status", "notifications", ["status"])
    op.create_index("ix_notifications_channel", "notifications", ["channel"])

    op.create_table(
        "emergency_contacts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("driver_id", sa.Integer(), sa.ForeignKey("drivers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("relationship", sa.String(64), nullable=False),
        sa.Column("phone", sa.String(40), nullable=False),
        sa.Column("email", sa.String(160), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("notify_sms", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notify_email", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_emergency_contacts_driver_id", "emergency_contacts", ["driver_id"])

    op.create_table(
        "response_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("accident_id", sa.Integer(), sa.ForeignKey("accidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=True),
        sa.Column("to_status", sa.String(32), nullable=True),
        sa.Column("previous_resource_json", sa.JSON(), nullable=True),
        sa.Column("new_resource_json", sa.JSON(), nullable=True),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_role", sa.String(32), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_response_history_accident_id", "response_history", ["accident_id"])

    op.create_table(
        "system_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("value_json", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_system_configs_key", "system_configs", ["key"], unique=True)


def downgrade() -> None:
    for table in [
        "system_configs",
        "response_history",
        "emergency_contacts",
        "notifications",
        "emergency_routes",
        "accident_evidence",
        "accidents",
        "police_stations",
        "ambulances",
        "hospitals",
        "driver_monitoring",
        "sensor_readings",
        "vehicles",
        "drivers",
        "users",
    ]:
        op.drop_table(table)
