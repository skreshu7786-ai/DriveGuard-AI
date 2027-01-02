"""Add DriverMonitoring HUD/landmark columns and SensorReading battery columns.

Revision ID: 0002_monitoring_hud_and_battery
Revises: 0001_initial_schema
Create Date: 2026-12-30
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_monitoring_hud_and_battery"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sensor_readings", sa.Column("battery_pct", sa.Float(), nullable=True))
    op.add_column("sensor_readings", sa.Column("battery_voltage", sa.Float(), nullable=True))

    op.add_column("driver_monitoring", sa.Column("mar", sa.Float(), nullable=True))
    op.add_column(
        "driver_monitoring",
        sa.Column("left_eye_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "driver_monitoring",
        sa.Column("right_eye_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "driver_monitoring",
        sa.Column("mouth_detected", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column("driver_monitoring", sa.Column("head_pitch", sa.Float(), nullable=True))
    op.add_column("driver_monitoring", sa.Column("head_yaw", sa.Float(), nullable=True))
    op.add_column("driver_monitoring", sa.Column("head_roll", sa.Float(), nullable=True))
    op.add_column("driver_monitoring", sa.Column("alertness_index", sa.Float(), nullable=True))
    op.add_column(
        "driver_monitoring",
        sa.Column("fatigue_status", sa.String(32), nullable=False, server_default="no_face"),
    )
    op.add_column(
        "driver_monitoring",
        sa.Column("ai_pipeline_status", sa.String(32), nullable=False, server_default="online"),
    )
    op.add_column("driver_monitoring", sa.Column("landmarks_json", sa.JSON(), nullable=True))


def downgrade() -> None:
    for col in (
        "landmarks_json",
        "ai_pipeline_status",
        "fatigue_status",
        "alertness_index",
        "head_roll",
        "head_yaw",
        "head_pitch",
        "mouth_detected",
        "right_eye_detected",
        "left_eye_detected",
        "mar",
    ):
        op.drop_column("driver_monitoring", col)
    op.drop_column("sensor_readings", "battery_voltage")
    op.drop_column("sensor_readings", "battery_pct")
