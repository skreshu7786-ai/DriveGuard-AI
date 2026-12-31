"""Emergency notifications history, read acknowledgment, retry, and gateway status."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Accident, Notification, User
from app.schemas import NotificationOut
from app.security import get_current_user, require_roles
from app.services.notification_service import dispatch_accident_notifications, retry_notification

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("/gateway-status")
def gateway_status(_user: User = Depends(get_current_user)):
    s = get_settings()
    return {
        "websocket": {"configured": True, "mode": "live"},
        "in_app": {"configured": True, "mode": "database_persisted"},
        "email_smtp": {
            "configured": bool(s.smtp_host and s.smtp_from_email),
            "host": s.smtp_host or None,
        },
        "sms_gateway": {
            "provider": s.sms_provider,
            "configured": (
                (s.sms_provider == "twilio" and bool(s.twilio_account_sid and s.twilio_auth_token and s.twilio_from_number))
                or (s.sms_provider == "webhook" and bool(s.sms_webhook_url))
            ),
        },
    }


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    channel: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    accident_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Notification)
    if current_user.role == "driver":
        q = q.filter(Notification.recipient_user_id == current_user.id)
    if channel:
        q = q.filter(Notification.channel == channel)
    if status_filter:
        q = q.filter(Notification.status == status_filter)
    if accident_id is not None:
        q = q.filter(Notification.accident_id == accident_id)
    return q.order_by(Notification.created_at.desc()).limit(limit).all()


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    n = db.get(Notification, notification_id)
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    if current_user.role == "driver" and n.recipient_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    n.is_read = True
    db.commit()
    db.refresh(n)
    return n


@router.post("/{notification_id}/retry", response_model=NotificationOut)
def retry(
    notification_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("responder", "admin")),
):
    n = db.get(Notification, notification_id)
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    try:
        return retry_notification(db, n)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/accidents/{accident_id}/dispatch", response_model=list[NotificationOut])
async def resend_accident_alerts(
    accident_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    return await dispatch_accident_notifications(db, acc)
