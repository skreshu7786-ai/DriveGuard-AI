"""Route optimization endpoints (NetworkX Dijkstra road graph + optional OSRM)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Accident, Driver, EmergencyRoute, SystemConfig, User, Vehicle
from app.schemas import EmergencyRouteOut, GeofenceConfigUpdate, RouteComputeRequest
from app.security import get_current_user, require_roles
from app.services.config_service import get_config_value
from app.services.geo_resources import haversine_km
from app.services.routing_service import (
    compute_and_save_route,
    compute_dijkstra_route,
    get_road_graph,
)

router = APIRouter(prefix="/api/routing", tags=["Route Optimization"])


@router.get("/graph")
def get_road_network_metadata(_user: User = Depends(get_current_user)):
    g = get_road_graph()
    nodes = [
        {"id": nid, "lat": d["lat"], "lng": d["lng"], "label": d["label"]}
        for nid, d in g.nodes(data=True)
    ]
    edges = [
        {
            "from": u,
            "to": v,
            "distance_km": d["distance_km"],
            "travel_time_min": d["travel_time_min"],
            "road_class": d["road_class"],
            "coords": [
                [g.nodes[u]["lat"], g.nodes[u]["lng"]],
                [g.nodes[v]["lat"], g.nodes[v]["lng"]],
            ],
        }
        for u, v, d in g.edges(data=True)
    ]
    return {"node_count": len(nodes), "edge_count": len(edges), "nodes": nodes, "edges": edges}


@router.get("/preview")
def preview_route(
    origin_lat: float = Query(..., ge=-90, le=90),
    origin_lng: float = Query(..., ge=-180, le=180),
    dest_lat: float = Query(..., ge=-90, le=90),
    dest_lng: float = Query(..., ge=-180, le=180),
    edge_weight_type: str = Query(default="travel_time_min"),
    _user: User = Depends(get_current_user),
):
    return compute_dijkstra_route(origin_lat, origin_lng, dest_lat, dest_lng, edge_weight_type)


@router.post("/compute", response_model=EmergencyRouteOut)
def compute_route(
    payload: RouteComputeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    acc = db.get(Accident, payload.accident_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Incident not found")
    try:
        return compute_and_save_route(
            db,
            accident=acc,
            resource_type=payload.resource_type,
            resource_id=payload.resource_id,
            edge_weight_type=payload.edge_weight_type,
            prefer_osrm=payload.prefer_osrm,
            actor_user_id=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/accidents/{accident_id}", response_model=list[EmergencyRouteOut])
def list_accident_routes(
    accident_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return (
        db.query(EmergencyRoute)
        .filter(EmergencyRoute.accident_id == accident_id)
        .order_by(EmergencyRoute.created_at.desc())
        .all()
    )


@router.get("/geofences")
def list_geofences_and_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = get_config_value(db, "geofences")
    zones = cfg.get("zones", [])
    vq = db.query(Vehicle)
    if current_user.role == "driver":
        drv = db.query(Driver).filter(Driver.user_id == current_user.id).first()
        vehicles = vq.filter(Vehicle.driver_id == drv.id).all() if drv else []
    else:
        vehicles = vq.all()

    alerts = []
    enabled_zones = [z for z in zones if z.get("enabled", True)]
    for v in vehicles:
        if v.last_lat is None or v.last_lng is None:
            continue
        distances = [
            {
                "zone_id": z["id"],
                "zone_name": z["name"],
                "distance_km": haversine_km(v.last_lat, v.last_lng, z["latitude"], z["longitude"]),
                "radius_km": float(z["radius_km"]),
                "inside": haversine_km(v.last_lat, v.last_lng, z["latitude"], z["longitude"]) <= float(z["radius_km"]),
            }
            for z in enabled_zones
        ]
        if enabled_zones and not any(d["inside"] for d in distances):
            nearest = min(distances, key=lambda d: d["distance_km"])
            alerts.append(
                {
                    "vehicle_id": v.id,
                    "plate_number": v.plate_number,
                    "esp32_device_id": v.esp32_device_id,
                    "latitude": v.last_lat,
                    "longitude": v.last_lng,
                    "nearest_zone": nearest["zone_name"],
                    "distance_to_center_km": nearest["distance_km"],
                    "zone_radius_km": nearest["radius_km"],
                    "breach_km": round(nearest["distance_km"] - nearest["radius_km"], 2),
                }
            )
    return {"zones": zones, "alerts": alerts}


@router.put("/geofences")
def update_geofences(
    payload: GeofenceConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "responder")),
):
    value = {"zones": [z.model_dump() for z in payload.zones]}
    row = db.query(SystemConfig).filter(SystemConfig.key == "geofences").first()
    if row:
        row.value_json = value
        row.updated_by = current_user.id
    else:
        db.add(
            SystemConfig(
                key="geofences",
                value_json=value,
                description="Circular geofence zones evaluated against live vehicle GPS coordinates.",
                updated_by=current_user.id,
            )
        )
    db.commit()
    return value
