"""Manual SOS, driver cancel window, medical card and escalation."""
import asyncio, logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.database import SessionLocal, get_db
from app.models import Accident, Driver, EmergencyContact, ResponseHistory, SensorReading, User, Vehicle
from app.security import require_roles
from app.services.accident_fusion import generate_incident_code
from app.services.geo_resources import select_best_resources_for_accident
from app.services.notification_service import cancel_accident_for_false_alarm, dispatch_accident_notifications
from app.services.routing_service import compute_and_save_route
from app.websocket_manager import ws_manager
from app.services import service_dispatch

router = APIRouter(prefix="/api/safety", tags=["Safety"])
CANCEL_SECONDS, ESCALATE_SECONDS = 15, 60
OPEN = ("detected", "verification_required", "confirmed")

class Location(BaseModel):
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)

def _driver(db, user):
    d = db.query(Driver).filter_by(user_id=user.id).first()
    if not d:
        raise HTTPException(404, "Driver profile not found")
    return d

def _aware(t):
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)

def _is_sos(a):
    return (a.notes or "").startswith("Manual SOS")

def _brief(a):
    left = CANCEL_SECONDS - (datetime.now(timezone.utc) - _aware(a.detected_at)).total_seconds()
    cancellable = a.status in OPEN and left > 0 and "Driver requested help" not in (a.notes or "") and (_is_sos(a) or a.severity_level != "high")
    return {"id": a.id, "code": a.incident_code, "status": a.status, "cancel_seconds": int(left) if cancellable else 0}

@router.post("/sos", status_code=201)
async def sos(body: Location, db=Depends(get_db), user: User = Depends(require_roles("driver"))):
    d = _driver(db, user)
    old = db.query(Accident).filter(Accident.driver_id == d.id, Accident.notes.like("Manual SOS%"),
                                    Accident.status.in_(OPEN + ("acknowledged",))).first()
    if old:
        return _brief(old)
    crash = db.query(Accident).filter(Accident.driver_id == d.id, Accident.status.in_(OPEN + ("acknowledged", "dispatched")),
                                      Accident.detected_at >= datetime.now(timezone.utc) - timedelta(hours=1)).order_by(Accident.id.desc()).first()
    if crash:  # one accident stays one incident
        if "Driver requested help" not in (crash.notes or ""):
            where = f" at {body.latitude:.5f},{body.longitude:.5f}" if body.latitude is not None and body.longitude is not None else ""
            crash.notes = f"{crash.notes or ''} | Driver requested help{where}".strip(" |")
            db.add(ResponseHistory(accident_id=crash.id, action="driver_sos", to_status=crash.status,
                                   actor_user_id=user.id, actor_role="driver", reason="Driver pressed SOS"))
            db.commit()
            await ws_manager.broadcast("driver_warning", {"warning_message": f"SOS: driver needs help, {crash.incident_code}"}, roles={"responder", "admin"})
        return _brief(crash)
    v = db.query(Vehicle).filter_by(driver_id=d.id).first()
    if not v:
        raise HTTPException(400, "No vehicle is linked to this driver")
    lat, lon, real = body.latitude, body.longitude, True
    if lat is None or lon is None:
        r = db.query(SensorReading).filter(SensorReading.vehicle_id == v.id, SensorReading.latitude.isnot(None)).order_by(SensorReading.id.desc()).first()
        if not r:
            raise HTTPException(400, "Location unavailable. Allow location access.")
        lat, lon, real = r.latitude, r.longitude, False
    a = Accident(incident_code=generate_incident_code(), vehicle_id=v.id, driver_id=d.id, status="confirmed",
                 event_type="confirmed_accident", latitude=lat, longitude=lon, severity_level="high", severity_score=100,
                 is_simulated=not real, detected_at=datetime.now(timezone.utc),
                 notes="Manual SOS" + ("" if real else " (last known vehicle location)"))
    db.add(a)
    db.flush()
    db.add(ResponseHistory(accident_id=a.id, action="manual_sos", to_status=a.status, actor_user_id=user.id, actor_role="driver"))
    db.commit()
    select_best_resources_for_accident(db, a, actor_user_id=user.id, actor_role="driver")
    for kind, rid in (("ambulance", a.selected_ambulance_id), ("hospital", a.selected_hospital_id)):
        if rid:
            compute_and_save_route(db, accident=a, resource_type=kind, resource_id=rid, actor_user_id=user.id)
    await dispatch_accident_notifications(db, a)
    return _brief(a)

@router.get("/active")
def active(db=Depends(get_db), user: User = Depends(require_roles("driver"))):
    a = db.query(Accident).filter(Accident.driver_id == _driver(db, user).id, Accident.status.in_(OPEN)).order_by(Accident.id.desc()).first()
    return _brief(a) if a else None

@router.post("/{accident_id}/im-ok")
async def im_ok(accident_id: int, db=Depends(get_db), user: User = Depends(require_roles("driver"))):
    a = db.get(Accident, accident_id)
    if not a or a.driver_id != _driver(db, user).id:
        raise HTTPException(404, "Incident not found")
    if not _brief(a)["cancel_seconds"]:
        raise HTTPException(409, "This alert can no longer be cancelled here")
    await cancel_accident_for_false_alarm(db, a, reason="Driver confirmed they are OK", actor_user_id=user.id, actor_role="driver")
    return {"ok": True}

@router.get("/{accident_id}/medical-card")
def medical_card(accident_id: int, db=Depends(get_db), user: User = Depends(require_roles("responder", "admin"))):
    a = db.get(Accident, accident_id)
    d = db.get(Driver, a.driver_id) if a and a.driver_id else None
    if not d:
        raise HTTPException(404, "No driver on this incident")
    contacts = db.query(EmergencyContact).filter_by(driver_id=d.id).all()
    return {"blood_group": d.blood_group, "medical_notes": d.medical_notes,
            "contacts": [{"name": c.name, "relationship": c.relationship, "phone": getattr(c, "phone", None)} for c in contacts]}

class Answer(BaseModel):
    accept: bool

@router.get("/services")
def services(db=Depends(get_db), user: User = Depends(require_roles("responder", "admin"))):
    return service_dispatch.board(db)

@router.post("/services/{accident_id}/{kind}")
def answer_service(accident_id: int, kind: str, body: Answer, db=Depends(get_db), user: User = Depends(require_roles("responder", "admin"))):
    a = db.get(Accident, accident_id)
    if not a or kind not in service_dispatch.KINDS or not service_dispatch.answer(db, a, kind, body.accept):
        raise HTTPException(409, "No pending request for this service")
    return {"ok": True}

def find_overdue(db):
    """Mark unacknowledged incidents as escalated, once each."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=ESCALATE_SECONDS)
    done = db.query(ResponseHistory.accident_id).filter(ResponseHistory.action == "escalated")
    rows = db.query(Accident).filter(Accident.status.in_(OPEN), Accident.detected_at <= cutoff,
                                     Accident.detected_at >= cutoff - timedelta(hours=1), ~Accident.id.in_(done)).all()
    for a in rows:
        db.add(ResponseHistory(accident_id=a.id, action="escalated", to_status=a.status, actor_role="system",
                               reason=f"Not acknowledged within {ESCALATE_SECONDS} seconds"))
    db.commit()
    return rows

async def escalation_loop():
    while True:
        await asyncio.sleep(10)
        try:
            with SessionLocal() as db:
                service_dispatch.sync(db)
                for a in find_overdue(db):
                    await ws_manager.broadcast("driver_warning", {"warning_message": f"ESCALATION: {a.incident_code} is not acknowledged"}, roles={"responder", "admin"})
        except Exception:
            logging.getLogger(__name__).exception("Escalation check failed")
