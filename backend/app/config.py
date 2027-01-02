"""Application configuration loaded from environment variables."""
from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEV_EPHEMERAL_SECRET = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "development"
    app_name: str = "DriveGuard AI-IoT Emergency Framework"
    debug: bool = True

    # PostgreSQL database URL (override in .env)
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/driveguard_ai_iot"

    # Security / JWT
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Evidence uploads
    evidence_dir: str = str(PROJECT_ROOT / "backend" / "uploads" / "evidence")
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Email / SMTP
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True

    # SMS Gateway
    sms_provider: str = "none"  # none | twilio | webhook
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    sms_webhook_url: str = ""
    sms_webhook_token: str = ""

    # MQTT Bridge (optional)
    mqtt_enabled: bool = False
    mqtt_broker_host: str = "localhost"
    mqtt_broker_port: int = 1883
    mqtt_topic: str = "driveguard/+/telemetry"
    mqtt_username: str = ""
    mqtt_password: str = ""

    # OSRM routing (optional external service)
    osrm_enabled: bool = False
    osrm_base_url: str = "https://router.project-osrm.org"

    # AI model paths
    eye_cnn_keras_path: str = str(PROJECT_ROOT / "ai_models" / "artifacts" / "eye_state_cnn.keras")
    eye_cnn_torch_path: str = str(PROJECT_ROOT / "ai_models" / "artifacts" / "eye_state_cnn.pt")
    accident_cnn_keras_path: str = str(PROJECT_ROOT / "ai_models" / "artifacts" / "accident_cnn.keras")
    accident_cnn_torch_path: str = str(PROJECT_ROOT / "ai_models" / "artifacts" / "accident_cnn.pt")
    yolo_model_path: str = str(PROJECT_ROOT / "ai_models" / "artifacts" / "yolov8n.pt")
    mediapipe_face_task_path: str = str(PROJECT_ROOT / "ai_models" / "artifacts" / "face_landmarker.task")

    # Seeding
    seed_demo_data: bool = True
    default_admin_email: str = "admin@driveguard-demo.com"
    default_admin_password: str = "Admin@12345!"

    # Default operational limits
    sensor_dedup_window_seconds: int = 60
    sensor_connection_timeout_seconds: int = 120
    data_retention_days: int = 90

    @property
    def cors_origin_list(self) -> List[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def effective_jwt_secret(self) -> str:
        if self.jwt_secret_key and len(self.jwt_secret_key) >= 16:
            return self.jwt_secret_key
        if self.environment.lower() == "production":
            raise RuntimeError(
                "JWT_SECRET_KEY must be set to a secure random string (>=16 chars) in production."
            )
        logger.warning(
            "JWT_SECRET_KEY not configured; using ephemeral development secret. "
            "Set JWT_SECRET_KEY in .env for persistent sessions."
        )
        return _DEV_EPHEMERAL_SECRET

    @property
    def evidence_path(self) -> Path:
        p = Path(self.evidence_dir)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        p.mkdir(parents=True, exist_ok=True)
        return p.resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
