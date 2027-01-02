"""Haversine distance, nearby resource search, and intelligent emergency resource selection."""
from __future__ import annotations

import math
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Accident, Ambulance, Hospital, PoliceStation, ResponseHistory


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Computes great-circle distance in kilometers using the Haversine formula."""
    r = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(r * c, 3)


def _hospital_suitability_score(
    hospital: Hospital, distance_km: float, severity_level: str
) -> float:
    """Lower is better cost / higher is better suitability (returned 0..100 higher=better)."""
    # Availability gates already filter out 'unavailable' and 0-bed facilities
    dist_score = max(0.0, 100.0 - distance_km * 5.0)
    trauma_bonus = {1: 28.0, 2: 16.0, 3: 6.0}.get(hospital.trauma_level, 8.0)
    if severity_level == "high":
        icu_bonus = 22.0 if hospital.has_icu else -25.0
        trauma_weight = 1.4
    elif severity_level == "medium":
        icu_bonus = 10.0 if hospital.has_icu else 0.0
        trauma_weight = 1.0
    else:
        icu_bonus = 4.0 if hospital.has_icu else 0.0
        trauma_weight = 0.6
    bed_bonus = min(15.0, hospital.available_beds * 0.8)
    busy_penalty = -18.0 if hospital.status == "busy" else 0.0
    return round(max(0.0, dist_score + trauma_bonus * trauma_weight + icu_bonus + bed_bonus + busy_penalty), 2)


def find_nearby_resources(
    db: Session,
    *,
    latitude: float,
    longitude: float,
    max_distance_km: float = 50.0,
    resource_type: Optional[str] = None,
    available_only: bool = False,
    severity_level: str = "medium",
) -> dict:
    result: dict = {"hospitals": [], "ambulances": [], "police_stations": []}

    if resource_type in (None, "all", "hospital"):
        q = db.query(Hospital)
        if available_only:
            q = q.filter(Hospital.status == "available", Hospital.available_beds > 0)
        items = []
        for h in q.all():
            d = haversine_km(latitude, longitude, h.latitude, h.longitude)
            if d <= max_distance_km:
                items.append(
                    {
                        "hospital": h,
                        "distance_km": d,
                        "suitability_score": _hospital_suitability_score(h, d, severity_level),
                    }
                )
        items.sort(key=lambda x: (-x["suitability_score"], x["distance_km"]))
        result["hospitals"] = items

    if resource_type in (None, "all", "ambulance"):
        q = db.query(Ambulance)
        if available_only:
            q = q.filter(Ambulance.status == "available")
        items = []
        for a in q.all():
            d = haversine_km(latitude, longitude, a.latitude, a.longitude)
            if d <= max_distance_km:
                items.append({"ambulance": a, "distance_km": d})
        items.sort(key=lambda x: (0 if x["ambulance"].status == "available" else 1, x["distance_km"]))
        result["ambulances"] = items

    if resource_type in (None, "all", "police"):
        q = db.query(PoliceStation)
        if available_only:
            q = q.filter(PoliceStation.status == "available", PoliceStation.units_available > 0)
        items = []
        for p in q.all():
            d = haversine_km(latitude, longitude, p.latitude, p.longitude)
            if d <= max_distance_km:
                items.append({"police": p, "distance_km": d})
        items.sort(key=lambda x: (0 if x["police"].status == "available" else 1, x["distance_km"]))
        result["police_stations"] = items

    return result


def select_best_resources_for_accident(
    db: Session,
    accident: Accident,
    *,
    actor_user_id: Optional[int] = None,
    actor_role: Optional[str] = None,
) -> dict:
    """
    Intelligently selects available hospital, ambulance, and police station using
    proximity, availability, bed count, trauma/ICU capability, and severity level.
    Strictly prevents unavailable resources from being selected.
    """
    nearby = find_nearby_resources(
        db,
        latitude=accident.latitude,
        longitude=accident.longitude,
        max_distance_km=100.0,
        available_only=True,
        severity_level=accident.severity_level,
    )

    prev_resources = {
        "hospital_id": accident.selected_hospital_id,
        "ambulance_id": accident.selected_ambulance_id,
        "police_id": accident.selected_police_id,
    }

    selected_hospital = nearby["hospitals"][0]["hospital"] if nearby["hospitals"] else None

    # Prefer ICU/advanced ambulance for high/medium severity when nearby
    amb_candidates = nearby["ambulances"]
    if amb_candidates:
        if accident.severity_level == "high":
            amb_candidates = sorted(
                amb_candidates,
                key=lambda x: (
                    0 if x["ambulance"].ambulance_type == "icu" else (1 if x["ambulance"].ambulance_type == "advanced" else 2),
                    x["distance_km"],
                ),
            )
        elif accident.severity_level == "medium":
            amb_candidates = sorted(
                amb_candidates,
                key=lambda x: (0 if x["ambulance"].ambulance_type in ("advanced", "icu") else 1, x["distance_km"]),
            )
        selected_ambulance = amb_candidates[0]["ambulance"]
    else:
        selected_ambulance = None

    selected_police = nearby["police_stations"][0]["police"] if nearby["police_stations"] else None

    accident.selected_hospital_id = selected_hospital.id if selected_hospital else None
    accident.selected_ambulance_id = selected_ambulance.id if selected_ambulance else None
    accident.selected_police_id = selected_police.id if selected_police else None

    new_resources = {
        "hospital_id": accident.selected_hospital_id,
        "ambulance_id": accident.selected_ambulance_id,
        "police_id": accident.selected_police_id,
    }
    rationale = {
        "hospital": (
            f"{selected_hospital.name} (Trauma L{selected_hospital.trauma_level}, ICU={selected_hospital.has_icu}, "
            f"beds={selected_hospital.available_beds}, {nearby['hospitals'][0]['distance_km']} km, "
            f"score={nearby['hospitals'][0]['suitability_score']})"
            if selected_hospital
            else "No available hospital with beds found within 100 km."
        ),
        "ambulance": (
            f"{selected_ambulance.call_sign} ({selected_ambulance.ambulance_type}, "
            f"{amb_candidates[0]['distance_km']} km)"
            if selected_ambulance
            else "No available ambulance found within 100 km."
        ),
        "police": (
            f"{selected_police.name} ({selected_police.units_available} units, "
            f"{nearby['police_stations'][0]['distance_km']} km)"
            if selected_police
            else "No available police station found within 100 km."
        ),
    }

    db.add(
        ResponseHistory(
            accident_id=accident.id,
            action="resources_auto_selected",
            from_status=accident.status,
            to_status=accident.status,
            previous_resource_json=prev_resources,
            new_resource_json=new_resources,
            actor_user_id=actor_user_id,
            actor_role=actor_role or "system",
            reason=f"Auto-selection for severity={accident.severity_level}",
            details_json=rationale,
        )
    )
    db.commit()
    db.refresh(accident)

    return {
        "hospital": selected_hospital,
        "ambulance": selected_ambulance,
        "police": selected_police,
        "rationale": rationale,
    }


def override_accident_resources(
    db: Session,
    accident: Accident,
    *,
    hospital_id: Optional[int],
    ambulance_id: Optional[int],
    police_id: Optional[int],
    reason: str,
    actor_user_id: int,
    actor_role: str,
) -> Accident:
    prev = {
        "hospital_id": accident.selected_hospital_id,
        "ambulance_id": accident.selected_ambulance_id,
        "police_id": accident.selected_police_id,
    }

    if hospital_id is not None:
        h = db.get(Hospital, hospital_id)
        if not h:
            raise ValueError(f"Hospital {hospital_id} not found")
        if h.status == "unavailable" or h.available_beds <= 0:
            raise ValueError(f"Hospital '{h.name}' is unavailable or has zero beds")
        accident.selected_hospital_id = h.id

    if ambulance_id is not None:
        a = db.get(Ambulance, ambulance_id)
        if not a:
            raise ValueError(f"Ambulance {ambulance_id} not found")
        if a.status in ("maintenance", "unavailable"):
            raise ValueError(f"Ambulance '{a.call_sign}' is {a.status} and cannot be assigned")
        if a.current_accident_id and a.current_accident_id != accident.id and a.status != "available":
            raise ValueError(f"Ambulance '{a.call_sign}' is currently assigned to another incident")
        accident.selected_ambulance_id = a.id

    if police_id is not None:
        p = db.get(PoliceStation, police_id)
        if not p:
            raise ValueError(f"Police station {police_id} not found")
        if p.status == "unavailable" or p.units_available <= 0:
            raise ValueError(f"Police station '{p.name}' has no available units")
        accident.selected_police_id = p.id

    accident.override_reason = reason
    new_res = {
        "hospital_id": accident.selected_hospital_id,
        "ambulance_id": accident.selected_ambulance_id,
        "police_id": accident.selected_police_id,
    }
    db.add(
        ResponseHistory(
            accident_id=accident.id,
            action="resources_overridden",
            from_status=accident.status,
            to_status=accident.status,
            previous_resource_json=prev,
            new_resource_json=new_res,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            reason=reason,
        )
    )
    db.commit()
    db.refresh(accident)
    return accident
