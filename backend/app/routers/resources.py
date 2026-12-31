"""Emergency resources (hospitals, ambulances, police), nearby Haversine lookup, selection & override."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Accident, Ambulance, Hospital, PoliceStation, User
from app.schemas import (
    AccidentOut,
    AmbulanceCreate,
    AmbulanceOut,
    AmbulanceUpdate,
    HospitalCreate,
    HospitalOut,
    HospitalUpdate,
    PoliceStationCreate,
    PoliceStationOut,
    PoliceStationUpdate,
    ResourceOverrideRequest,
)
from app.security import get_current_user, require_roles
from app.services.geo_resources import (
    find_nearby_resources,
    override_accident_resources,
    select_best_resources_for_accident,
)

router = APIRouter(prefix="/api/resources", tags=["Emergency Resources"])


@router.get("/nearby")
def get_nearby(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    max_distance_km: float = Query(default=30.0, gt=0, le=200),
    resource_type: Optional[str] = Query(default="all"),
    available_only: bool = Query(default=False),
    severity_level: str = Query(default="medium"),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    data = find_nearby_resources(
        db,
        latitude=latitude,
        longitude=longitude,
        max_distance_km=max_distance_km,
        resource_type=resource_type,
        available_only=available_only,
        severity_level=severity_level,
    )
    return {
        "origin": {"latitude": latitude, "longitude": longitude},
        "distance_method": "haversine_great_circle_km",
        "hospitals": [
            {
                **HospitalOut.model_validate(x["hospital"]).model_dump(),
                "distance_km": x["distance_km"],
                "suitability_score": x["suitability_score"],
            }
            for x in data["hospitals"]
        ],
        "ambulances": [
            {
                **AmbulanceOut.model_validate(x["ambulance"]).model_dump(),
                "distance_km": x["distance_km"],
            }
            for x in data["ambulances"]
        ],
        "police_stations": [
            {
                **PoliceStationOut.model_validate(x["police"]).model_dump(),
                "distance_km": x["distance_km"],
            }
            for x in data["police_stations"]
        ],
    }


@router.post("/accidents/{accident_id}/auto-select")
def auto_select_resources(
    accident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    res = select_best_resources_for_accident(
        db, acc, actor_user_id=current_user.id, actor_role=current_user.role
    )
    return {
        "accident": AccidentOut.model_validate(acc),
        "selected_hospital": HospitalOut.model_validate(res["hospital"]) if res["hospital"] else None,
        "selected_ambulance": AmbulanceOut.model_validate(res["ambulance"]) if res["ambulance"] else None,
        "selected_police": PoliceStationOut.model_validate(res["police"]) if res["police"] else None,
        "rationale": res["rationale"],
    }


@router.post("/accidents/{accident_id}/override", response_model=AccidentOut)
def override_resources(
    accident_id: int,
    payload: ResourceOverrideRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("responder", "admin")),
):
    acc = db.get(Accident, accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    try:
        return override_accident_resources(
            db,
            acc,
            hospital_id=payload.hospital_id,
            ambulance_id=payload.ambulance_id,
            police_id=payload.police_id,
            reason=payload.reason,
            actor_user_id=current_user.id,
            actor_role=current_user.role,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# --- Hospitals CRUD ---
@router.get("/hospitals", response_model=list[HospitalOut])
def list_hospitals(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(Hospital).order_by(Hospital.id.asc()).all()


@router.post("/hospitals", response_model=HospitalOut, status_code=status.HTTP_201_CREATED)
def create_hospital(
    payload: HospitalCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    if db.query(Hospital).filter(Hospital.code == payload.code).first():
        raise HTTPException(status_code=409, detail="Hospital code already exists")
    h = Hospital(**payload.model_dump())
    db.add(h)
    db.commit()
    db.refresh(h)
    return h


@router.patch("/hospitals/{hospital_id}", response_model=HospitalOut)
def update_hospital(
    hospital_id: int,
    payload: HospitalUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "responder")),
):
    h = db.get(Hospital, hospital_id)
    if not h:
        raise HTTPException(status_code=404, detail="Hospital not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(h, k, v)
    db.commit()
    db.refresh(h)
    return h


@router.delete("/hospitals/{hospital_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_hospital(
    hospital_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    h = db.get(Hospital, hospital_id)
    if not h:
        raise HTTPException(status_code=404, detail="Hospital not found")
    db.delete(h)
    db.commit()


# --- Ambulances CRUD ---
@router.get("/ambulances", response_model=list[AmbulanceOut])
def list_ambulances(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(Ambulance).order_by(Ambulance.id.asc()).all()


@router.post("/ambulances", response_model=AmbulanceOut, status_code=status.HTTP_201_CREATED)
def create_ambulance(
    payload: AmbulanceCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    if db.query(Ambulance).filter(Ambulance.call_sign == payload.call_sign).first():
        raise HTTPException(status_code=409, detail="Ambulance call sign already exists")
    a = Ambulance(**payload.model_dump())
    db.add(a)
    db.commit()
    db.refresh(a)
    return a


@router.patch("/ambulances/{ambulance_id}", response_model=AmbulanceOut)
def update_ambulance(
    ambulance_id: int,
    payload: AmbulanceUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "responder")),
):
    a = db.get(Ambulance, ambulance_id)
    if not a:
        raise HTTPException(status_code=404, detail="Ambulance not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    db.commit()
    db.refresh(a)
    return a


@router.delete("/ambulances/{ambulance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ambulance(
    ambulance_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    a = db.get(Ambulance, ambulance_id)
    if not a:
        raise HTTPException(status_code=404, detail="Ambulance not found")
    db.delete(a)
    db.commit()


# --- Police Stations CRUD ---
@router.get("/police", response_model=list[PoliceStationOut])
def list_police(db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    return db.query(PoliceStation).order_by(PoliceStation.id.asc()).all()


@router.post("/police", response_model=PoliceStationOut, status_code=status.HTTP_201_CREATED)
def create_police(
    payload: PoliceStationCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    if db.query(PoliceStation).filter(PoliceStation.code == payload.code).first():
        raise HTTPException(status_code=409, detail="Police station code already exists")
    p = PoliceStation(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.patch("/police/{police_id}", response_model=PoliceStationOut)
def update_police(
    police_id: int,
    payload: PoliceStationUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles("admin", "responder")),
):
    p = db.get(PoliceStation, police_id)
    if not p:
        raise HTTPException(status_code=404, detail="Police station not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    db.refresh(p)
    return p


@router.delete("/police/{police_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_police(
    police_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_roles("admin")),
):
    p = db.get(PoliceStation, police_id)
    if not p:
        raise HTTPException(status_code=404, detail="Police station not found")
    db.delete(p)
    db.commit()
