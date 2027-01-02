"""Demo dispatch to hospital, ambulance and police. Nothing is sent to real services.
State is kept in ResponseHistory, so no migration is needed."""
from datetime import datetime, timedelta, timezone
from app.models import Accident, Ambulance, Hospital, PoliceStation, ResponseHistory
from app.services.geo_resources import haversine_km
from app.services.routing_service import compute_and_save_route

TIMEOUT = 60
OPEN = ("detected", "verification_required", "confirmed", "acknowledged", "dispatched")
KINDS = {
    "hospital": (Hospital, "selected_hospital_id", lambda r: r.has_emergency_room and r.available_beds > 0),
    "ambulance": (Ambulance, "selected_ambulance_id", lambda r: r.status == "available"),
    "police": (PoliceStation, "selected_police_id", lambda r: r.status == "available" and r.units_available > 0),
}

def _log(db, a, state, kind, rid):
    db.add(ResponseHistory(accident_id=a.id, action=f"service_{state}", to_status=a.status, actor_role="system",
                           reason=f"{kind}: {state}", details_json={"kind": kind, "rid": rid}))
    db.flush()

def history(db, a, kind):
    rows = db.query(ResponseHistory).filter(ResponseHistory.accident_id == a.id,
                                            ResponseHistory.action.like("service_%")).order_by(ResponseHistory.id).all()
    return [r for r in rows if r.details_json["kind"] == kind]

def _next(db, a, kind, why):
    Model, field, usable = KINDS[kind]
    _log(db, a, why, kind, getattr(a, field))
    tried = {r.details_json["rid"] for r in history(db, a, kind)}
    options = [r for r in db.query(Model).all() if r.id not in tried and usable(r)]
    if not options:
        _log(db, a, "none_left", kind, getattr(a, field))
        return
    best = min(options, key=lambda r: haversine_km(a.latitude, a.longitude, r.latitude, r.longitude))
    setattr(a, field, best.id)
    _log(db, a, "sent", kind, best.id)
    if kind != "police":
        compute_and_save_route(db, accident=a, resource_type=kind, resource_id=best.id, actor_user_id=None)

def sync(db):
    """Send new selections and move on from unanswered ones."""
    now = datetime.now(timezone.utc)
    rows = db.query(Accident).filter(Accident.status.in_(OPEN), Accident.detected_at >= now - timedelta(hours=1)).all()
    for a in rows:
        for kind, (_, field, _u) in KINDS.items():
            rid = getattr(a, field)
            if not rid:
                continue
            h = history(db, a, kind)
            last = h[-1] if h else None
            if not last or last.details_json["rid"] != rid:
                _log(db, a, "sent", kind, rid)
            elif last.action == "service_sent":
                at = last.created_at if last.created_at.tzinfo else last.created_at.replace(tzinfo=timezone.utc)
                if (now - at).total_seconds() >= TIMEOUT:
                    _next(db, a, kind, "no_answer")
    db.commit()
    return rows

def answer(db, a, kind, accept):
    h = history(db, a, kind)
    if not h or h[-1].action != "service_sent":
        return False
    if accept:
        _log(db, a, "accepted", kind, h[-1].details_json["rid"])
    else:
        _next(db, a, kind, "rejected")
    db.commit()
    return True

def board(db):
    out = []
    for a in sorted(sync(db), key=lambda x: -x.id):
        services = []
        for kind, (Model, field, _u) in KINDS.items():
            r = db.get(Model, getattr(a, field)) if getattr(a, field) else None
            h = history(db, a, kind)
            if r:
                services.append({"kind": kind, "name": getattr(r, "name", None) or r.call_sign,
                                 "state": h[-1].action.removeprefix("service_") if h else "sent"})
        out.append({"id": a.id, "code": a.incident_code, "severity": a.severity_level, "notes": a.notes,
                    "plate": a.vehicle.plate_number if a.vehicle else None,
                    "lat": a.latitude, "lon": a.longitude, "services": services})
    return out
