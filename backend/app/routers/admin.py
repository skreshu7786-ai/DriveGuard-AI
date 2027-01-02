"""Admin management endpoints: users, system configs, AI model reports, data retention."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import PROJECT_ROOT
from app.database import get_db
from app.models import DriverMonitoring, SensorReading, SystemConfig, User
from app.schemas import SystemConfigUpdate, UserAdminCreate, UserAdminUpdate, UserOut
from app.security import hash_password, require_roles
from app.services.config_service import get_config_value
from app.services.driver_monitoring import get_monitoring_engine

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    return db.query(User).order_by(User.id.asc()).all()


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserAdminCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    u = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        phone=payload.phone,
        is_active=payload.is_active,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserAdminUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(u, k, v)
    db.commit()
    db.refresh(u)
    return u


@router.get("/configs")
def list_configs(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    rows = db.query(SystemConfig).order_by(SystemConfig.key.asc()).all()
    return [
        {
            "key": r.key,
            "value_json": r.value_json,
            "description": r.description,
            "updated_at": r.updated_at,
        }
        for r in rows
    ]


@router.put("/configs/{key}")
def update_config(
    key: str,
    payload: SystemConfigUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_roles("admin")),
):
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    if row:
        row.value_json = payload.value_json
        if payload.description is not None:
            row.description = payload.description
        row.updated_by = admin.id
    else:
        row = SystemConfig(
            key=key,
            value_json=payload.value_json,
            description=payload.description,
            updated_by=admin.id,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    return {"key": row.key, "value_json": row.value_json, "description": row.description}


@router.get("/models/status")
def admin_models_status(_admin: User = Depends(require_roles("admin", "responder"))):
    status_data = get_monitoring_engine().models_status()
    report_path = Path(PROJECT_ROOT) / "ai_models" / "artifacts" / "evaluation_report.json"
    eval_report = None
    if report_path.exists():
        eval_report = json.loads(report_path.read_text(encoding="utf-8"))
    return {"runtime_backends": status_data, "evaluation_report": eval_report}


@router.post("/retention/cleanup")
def run_retention_cleanup(
    dry_run: bool = True,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    cfg = get_config_value(db, "data_retention")
    now = datetime.now(timezone.utc)
    sensor_cutoff = now - timedelta(days=int(cfg.get("sensor_readings_days", 90)))
    mon_cutoff = now - timedelta(days=int(cfg.get("monitoring_records_days", 30)))

    sensor_q = db.query(SensorReading).filter(SensorReading.server_timestamp < sensor_cutoff)
    mon_q = db.query(DriverMonitoring).filter(DriverMonitoring.created_at < mon_cutoff)
    s_count = sensor_q.count()
    m_count = mon_q.count()

    if not dry_run:
        sensor_q.delete(synchronize_session=False)
        mon_q.delete(synchronize_session=False)
        db.commit()

    return {
        "dry_run": dry_run,
        "sensor_readings_matched": s_count,
        "monitoring_records_matched": m_count,
        "policy": cfg,
    }
