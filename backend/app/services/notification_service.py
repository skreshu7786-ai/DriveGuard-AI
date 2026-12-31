"""
Emergency Notification Service
==============================
Channels:
- WebSocket real-time push
- In-app persisted notifications
- SMTP email (ONLY marked 'sent' if SMTP server accepts the message; else 'unconfigured'/'failed')
- Extensible SMS Gateway interface (Twilio / HTTP Webhook; NEVER claims 'delivered' unless confirmed)
"""
from __future__ import annotations

import logging
import smtplib
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Accident,
    Ambulance,
    EmergencyContact,
    Hospital,
    Notification,
    PoliceStation,
    ResponseHistory,
    User,
    Vehicle,
)
from app.websocket_manager import ws_manager

logger = logging.getLogger(__name__)


class SMSGatewayResult:
    def __init__(self, status: str, external_id: Optional[str] = None, error: Optional[str] = None) -> None:
        self.status = status  # sent | delivered | failed | unconfigured
        self.external_id = external_id
        self.error = error


class SMSProvider(ABC):
    @abstractmethod
    def send(self, to_phone: str, body: str) -> SMSGatewayResult: ...


class UnconfiguredSMSProvider(SMSProvider):
    def send(self, to_phone: str, body: str) -> SMSGatewayResult:
        return SMSGatewayResult(
            status="unconfigured",
            error="SMS gateway credentials not configured (set SMS_PROVIDER=twilio|webhook in .env).",
        )


class TwilioSMSProvider(SMSProvider):
    def __init__(self, sid: str, token: str, from_number: str) -> None:
        self.sid = sid
        self.token = token
        self.from_number = from_number

    def send(self, to_phone: str, body: str) -> SMSGatewayResult:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.sid}/Messages.json"
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    url,
                    data={"To": to_phone, "From": self.from_number, "Body": body},
                    auth=(self.sid, self.token),
                )
            if 200 <= resp.status_code < 300:
                sid = resp.json().get("sid")
                return SMSGatewayResult(status="sent", external_id=sid)
            return SMSGatewayResult(status="failed", error=f"Twilio HTTP {resp.status_code}: {resp.text[:200]}")
        except Exception as exc:
            return SMSGatewayResult(status="failed", error=str(exc))


class WebhookSMSProvider(SMSProvider):
    def __init__(self, webhook_url: str, token: str = "") -> None:
        self.webhook_url = webhook_url
        self.token = token

    def send(self, to_phone: str, body: str) -> SMSGatewayResult:
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(self.webhook_url, json={"to": to_phone, "body": body}, headers=headers)
            if 200 <= resp.status_code < 300:
                ext_id = resp.json().get("message_id") if "application/json" in resp.headers.get("content-type", "") else None
                return SMSGatewayResult(status="sent", external_id=ext_id)
            return SMSGatewayResult(status="failed", error=f"Webhook HTTP {resp.status_code}: {resp.text[:200]}")
        except Exception as exc:
            return SMSGatewayResult(status="failed", error=str(exc))


def get_sms_provider() -> SMSProvider:
    s = get_settings()
    if s.sms_provider == "twilio" and s.twilio_account_sid and s.twilio_auth_token and s.twilio_from_number:
        return TwilioSMSProvider(s.twilio_account_sid, s.twilio_auth_token, s.twilio_from_number)
    if s.sms_provider == "webhook" and s.sms_webhook_url:
        return WebhookSMSProvider(s.sms_webhook_url, s.sms_webhook_token)
    return UnconfiguredSMSProvider()


def send_smtp_email(to_email: str, subject: str, body_text: str) -> SMSGatewayResult:
    s = get_settings()
    if not (s.smtp_host and s.smtp_from_email):
        return SMSGatewayResult(
            status="unconfigured",
            error="SMTP credentials not configured (set SMTP_HOST and SMTP_FROM_EMAIL in .env).",
        )
    msg = EmailMessage()
    msg["From"] = s.smtp_from_email
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body_text)

    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_use_tls:
                smtp.starttls()
            if s.smtp_username and s.smtp_password:
                smtp.login(s.smtp_username, s.smtp_password)
            smtp.send_message(msg)
        return SMSGatewayResult(status="sent")
    except Exception as exc:
        logger.warning("SMTP send failed to %s: %s", to_email, exc)
        return SMSGatewayResult(status="failed", error=str(exc))


def build_accident_payload(db: Session, accident: Accident) -> dict:
    vehicle = db.get(Vehicle, accident.vehicle_id)
    hospital = db.get(Hospital, accident.selected_hospital_id) if accident.selected_hospital_id else None
    ambulance = db.get(Ambulance, accident.selected_ambulance_id) if accident.selected_ambulance_id else None
    police = db.get(PoliceStation, accident.selected_police_id) if accident.selected_police_id else None
    return {
        "accident_id": accident.id,
        "incident_code": accident.incident_code,
        "status": accident.status,
        "event_type": accident.event_type,
        "timestamp": accident.detected_at.isoformat(),
        "latitude": accident.latitude,
        "longitude": accident.longitude,
        "preliminary_severity": accident.severity_level,
        "severity_score": accident.severity_score,
        "accident_confidence": accident.accident_confidence,
        "is_simulated": accident.is_simulated,
        "vehicle": {
            "plate_number": vehicle.plate_number if vehicle else None,
            "make_model": f"{vehicle.make} {vehicle.model}" if vehicle else None,
            "esp32_device_id": vehicle.esp32_device_id if vehicle else None,
        },
        "selected_resources": {
            "hospital": hospital.name if hospital else None,
            "ambulance": ambulance.call_sign if ambulance else None,
            "police": police.name if police else None,
        },
        "triage_notice": "Preliminary triage only — not a medical diagnosis.",
    }


def _format_alert_text(payload: dict) -> str:
    res = payload.get("selected_resources", {})
    veh = payload.get("vehicle", {})
    return (
        f"[DriveGuard AI-IoT {'SIMULATED ' if payload.get('is_simulated') else ''}ALERT]\n"
        f"Incident: {payload.get('incident_code')} ({payload.get('status')})\n"
        f"Time: {payload.get('timestamp')}\n"
        f"GPS: {payload.get('latitude')}, {payload.get('longitude')}\n"
        f"Preliminary Severity: {str(payload.get('preliminary_severity', '')).upper()} "
        f"(Score: {payload.get('severity_score')}/100 — not a medical diagnosis)\n"
        f"Vehicle: {veh.get('plate_number')} ({veh.get('make_model')})\n"
        f"Selected Hospital: {res.get('hospital') or 'Pending'}\n"
        f"Selected Ambulance: {res.get('ambulance') or 'Pending'}\n"
        f"Selected Police: {res.get('police') or 'Pending'}\n"
    )


async def dispatch_accident_notifications(db: Session, accident: Accident) -> list[Notification]:
    """Dispatches in-app, WebSocket, email (if configured), and SMS (if configured)."""
    payload = build_accident_payload(db, accident)
    subject = (
        f"{'[SIMULATED] ' if accident.is_simulated else ''}"
        f"Emergency Alert: {accident.incident_code} ({accident.severity_level.upper()})"
    )
    body_text = _format_alert_text(payload)
    now = datetime.now(timezone.utc)
    created: list[Notification] = []

    # 1. WebSocket live broadcast to responders & admins (+ owning driver)
    delivered_ws = await ws_manager.broadcast(
        event="accident_alert",
        data=payload,
        roles={"responder", "admin"},
    )
    ws_notif = Notification(
        accident_id=accident.id,
        recipient_contact="role:responder,admin",
        channel="websocket",
        status="delivered" if delivered_ws > 0 else "sent",
        subject=subject,
        payload_json={**payload, "active_ws_recipients": delivered_ws},
        sent_at=now,
    )
    db.add(ws_notif)
    created.append(ws_notif)

    # 2. Persisted in-app notifications for responders & admins
    staff = db.query(User).filter(User.role.in_(["responder", "admin"]), User.is_active.is_(True)).all()
    for user in staff:
        n = Notification(
            accident_id=accident.id,
            recipient_user_id=user.id,
            recipient_contact=user.email,
            channel="in_app",
            status="delivered",
            subject=subject,
            payload_json=payload,
            sent_at=now,
        )
        db.add(n)
        created.append(n)

    # 3. Emergency contacts email / SMS (honestly labeled 'unconfigured' if no creds)
    contacts = []
    if accident.driver_id:
        contacts = (
            db.query(EmergencyContact)
            .filter(EmergencyContact.driver_id == accident.driver_id)
            .order_by(EmergencyContact.priority.asc())
            .all()
        )
    sms_provider = get_sms_provider()

    for c in contacts:
        if c.notify_email and c.email:
            res = send_smtp_email(c.email, subject, body_text)
            n = Notification(
                accident_id=accident.id,
                recipient_contact=c.email,
                channel="email",
                status=res.status,
                subject=subject,
                payload_json=payload,
                error_message=res.error,
                external_message_id=res.external_id,
                sent_at=now if res.status == "sent" else None,
            )
            db.add(n)
            created.append(n)
        if c.notify_sms and c.phone:
            res = sms_provider.send(c.phone, body_text)
            n = Notification(
                accident_id=accident.id,
                recipient_contact=c.phone,
                channel="sms",
                status=res.status,
                subject=subject,
                payload_json=payload,
                error_message=res.error,
                external_message_id=res.external_id,
                sent_at=now if res.status in ("sent", "delivered") else None,
            )
            db.add(n)
            created.append(n)

    db.commit()
    for n in created:
        db.refresh(n)
    return created


def retry_notification(db: Session, notif: Notification) -> Notification:
    if notif.status in ("delivered", "cancelled"):
        raise ValueError(f"Notification in status '{notif.status}' cannot be retried")
    if notif.retry_count >= notif.max_retries:
        raise ValueError("Maximum retry attempts reached")

    notif.retry_count += 1
    body_text = _format_alert_text(notif.payload_json or {})
    now = datetime.now(timezone.utc)

    if notif.channel == "email" and notif.recipient_contact:
        res = send_smtp_email(notif.recipient_contact, notif.subject, body_text)
        notif.status = res.status
        notif.error_message = res.error
        notif.external_message_id = res.external_id
        notif.sent_at = now if res.status == "sent" else None
    elif notif.channel == "sms" and notif.recipient_contact:
        res = get_sms_provider().send(notif.recipient_contact, body_text)
        notif.status = res.status
        notif.error_message = res.error
        notif.external_message_id = res.external_id
        notif.sent_at = now if res.status in ("sent", "delivered") else None
    else:
        notif.status = "sent"
        notif.error_message = None
        notif.sent_at = now

    db.commit()
    db.refresh(notif)
    return notif


async def cancel_accident_for_false_alarm(
    db: Session,
    accident: Accident,
    *,
    reason: str,
    actor_user_id: int,
    actor_role: str,
) -> dict:
    """Marks an incident as false_alarm, releases dispatched ambulance, and cancels pending alerts."""
    now = datetime.now(timezone.utc)
    prev_status = accident.status
    accident.status = "false_alarm"
    accident.event_type = "false_alarm"
    accident.resolved_at = now
    accident.notes = f"{accident.notes + ' | ' if accident.notes else ''}False alarm: {reason}"

    if accident.selected_ambulance_id:
        amb = db.get(Ambulance, accident.selected_ambulance_id)
        if amb and amb.current_accident_id == accident.id:
            amb.status = "available"
            amb.current_accident_id = None

    cancelled_count = 0
    for n in db.query(Notification).filter(Notification.accident_id == accident.id).all():
        if n.status in ("pending", "failed", "unconfigured", "sent"):
            n.status = "cancelled"
            n.cancelled_at = now
            n.cancelled_by = actor_user_id
            n.cancellation_reason = reason
            cancelled_count += 1

    db.add(
        ResponseHistory(
            accident_id=accident.id,
            action="false_alarm_cancelled",
            from_status=prev_status,
            to_status="false_alarm",
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason=reason,
            details_json={"cancelled_notifications": cancelled_count},
        )
    )
    db.commit()
    db.refresh(accident)

    await ws_manager.broadcast(
        event="accident_cancelled",
        data={
            "accident_id": accident.id,
            "incident_code": accident.incident_code,
            "status": "false_alarm",
            "reason": reason,
        },
        roles={"responder", "admin", "driver"},
    )
    return {"accident": accident, "cancelled_notifications": cancelled_count}
