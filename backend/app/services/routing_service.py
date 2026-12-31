"""Road network graph & Dijkstra shortest-path routing with optional OSRM integration."""
from __future__ import annotations

import logging
from typing import Optional

import httpx
import networkx as nx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Accident, Ambulance, EmergencyRoute, Hospital, PoliceStation
from app.services.geo_resources import haversine_km

logger = logging.getLogger(__name__)

THEORETICAL_DISCLAIMER = (
    "THEORETICAL SHORTEST PATH (NetworkX Dijkstra over simplified road-graph edge weights). "
    "Does NOT include live traffic congestion, road closures, or turn-by-turn signal delays."
)
OSRM_DISCLAIMER = (
    "OSM ROAD GEOMETRY (OSRM driving route). Estimated travel time uses static road-speed "
    "profiles and does NOT reflect live traffic conditions."
)

# Representative Hyderabad arterial road intersections (real OSM-aligned lat/lng)
ROAD_NODES: dict[str, tuple[float, float, str]] = {
    "HITECH": (17.4435, 78.3772, "HITEC City Junction"),
    "MADHAPUR": (17.4483, 78.3915, "Madhapur Main Rd"),
    "GACHIBOWLI": (17.4401, 78.3489, "Gachibowli ORR Exit"),
    "RAIDURG": (17.4342, 78.3869, "Raidurg Metro"),
    "JUBILEE_CP": (17.4312, 78.4071, "Jubilee Hills Check Post"),
    "KBR_PARK": (17.4248, 78.4235, "KBR Park Junction"),
    "FILMNAGAR": (17.4170, 78.4095, "Film Nagar Rd"),
    "TOLICHOWKI": (17.3999, 78.4141, "Tolichowki Flyover"),
    "MEHDIPATNAM": (17.3950, 78.4398, "Mehdipatnam Circle"),
    "MASAB_TANK": (17.4018, 78.4525, "Masab Tank"),
    "BANJARA_1": (17.4156, 78.4352, "Banjara Hills Rd 1"),
    "BANJARA_12": (17.4126, 78.4481, "Banjara Hills Rd 12"),
    "PANJAGUTTA": (17.4264, 78.4510, "Panjagutta Cross Rd"),
    "SOMAJIGUDA": (17.4239, 78.4583, "Somajiguda Circle"),
    "AMEERPET": (17.4375, 78.4483, "Ameerpet X Rd"),
    "SR_NAGAR": (17.4436, 78.4426, "SR Nagar"),
    "KUKATPALLY": (17.4849, 78.4138, "Kukatpally Y Junction"),
    "BALANAGAR": (17.4706, 78.4494, "Balanagar Main Rd"),
    "BEGUMPET": (17.4436, 78.4670, "Begumpet Flyover"),
    "PARADISE": (17.4416, 78.4867, "Paradise Circle"),
    "SEC_RWS": (17.4399, 78.4983, "Secunderabad Station"),
    "TANK_BUND": (17.4239, 78.4738, "Tank Bund / Necklace Rd"),
    "KHAIRATABAD": (17.4119, 78.4628, "Khairatabad Junction"),
    "LAKDIKAPUL": (17.4037, 78.4638, "Lakdikapul"),
    "NAMPALLY": (17.3901, 78.4694, "Nampally"),
    "ABIDS": (17.3905, 78.4761, "Abids GPO"),
    "KOTI": (17.3850, 78.4867, "Koti Women's College"),
    "AFZALGUNJ": (17.3753, 78.4744, "Afzalgunj"),
    "CHARMINAR": (17.3616, 78.4747, "Charminar"),
    "CHADERGHAT": (17.3774, 78.4979, "Chaderghat"),
    "DILSUKHNAGAR": (17.3688, 78.5247, "Dilsukhnagar"),
    "LB_NAGAR": (17.3457, 78.5522, "LB Nagar Ring Rd"),
    "UPPAL": (17.4058, 78.5591, "Uppal X Rd"),
    "TARNAKA": (17.4282, 78.5326, "Tarnaka Junction"),
    "HABSIGUDA": (17.4202, 78.5403, "Habsiguda"),
    "MUSHEERABAD": (17.4184, 78.4978, "Musheerabad"),
    "RTC_XRD": (17.4071, 78.4974, "RTC Cross Roads"),
    "HIMAYATNAGAR": (17.4021, 78.4841, "Himayatnagar"),
    "ATTAPUR": (17.3679, 78.4316, "Attapur PVNR Expressway"),
    "SHAMSHABAD_N": (17.3320, 78.4290, "Rajendranagar PVNR"),
}

# (node_a, node_b, avg_speed_kmh, road_class)
ROAD_EDGES: list[tuple[str, str, float, str]] = [
    ("GACHIBOWLI", "HITECH", 55, "arterial"),
    ("GACHIBOWLI", "RAIDURG", 60, "highway"),
    ("GACHIBOWLI", "TOLICHOWKI", 55, "arterial"),
    ("HITECH", "MADHAPUR", 40, "arterial"),
    ("HITECH", "RAIDURG", 42, "arterial"),
    ("MADHAPUR", "JUBILEE_CP", 38, "arterial"),
    ("MADHAPUR", "KUKATPALLY", 42, "arterial"),
    ("RAIDURG", "JUBILEE_CP", 42, "arterial"),
    ("RAIDURG", "FILMNAGAR", 40, "local"),
    ("JUBILEE_CP", "KBR_PARK", 38, "arterial"),
    ("JUBILEE_CP", "FILMNAGAR", 35, "local"),
    ("JUBILEE_CP", "SR_NAGAR", 34, "arterial"),
    ("KBR_PARK", "BANJARA_1", 36, "arterial"),
    ("KBR_PARK", "PANJAGUTTA", 36, "arterial"),
    ("FILMNAGAR", "TOLICHOWKI", 35, "local"),
    ("FILMNAGAR", "BANJARA_1", 32, "local"),
    ("TOLICHOWKI", "MEHDIPATNAM", 35, "arterial"),
    ("TOLICHOWKI", "ATTAPUR", 45, "arterial"),
    ("MEHDIPATNAM", "MASAB_TANK", 35, "arterial"),
    ("MEHDIPATNAM", "ATTAPUR", 50, "highway"),
    ("ATTAPUR", "SHAMSHABAD_N", 65, "highway"),
    ("ATTAPUR", "AFZALGUNJ", 32, "local"),
    ("MASAB_TANK", "BANJARA_12", 34, "arterial"),
    ("MASAB_TANK", "LAKDIKAPUL", 35, "arterial"),
    ("BANJARA_1", "BANJARA_12", 30, "local"),
    ("BANJARA_1", "PANJAGUTTA", 32, "arterial"),
    ("BANJARA_12", "KHAIRATABAD", 32, "arterial"),
    ("BANJARA_12", "SOMAJIGUDA", 30, "local"),
    ("PANJAGUTTA", "SOMAJIGUDA", 34, "arterial"),
    ("PANJAGUTTA", "AMEERPET", 32, "arterial"),
    ("SOMAJIGUDA", "BEGUMPET", 36, "arterial"),
    ("SOMAJIGUDA", "KHAIRATABAD", 35, "arterial"),
    ("AMEERPET", "SR_NAGAR", 30, "arterial"),
    ("AMEERPET", "BEGUMPET", 32, "arterial"),
    ("SR_NAGAR", "BALANAGAR", 38, "arterial"),
    ("KUKATPALLY", "BALANAGAR", 40, "arterial"),
    ("BALANAGAR", "BEGUMPET", 38, "arterial"),
    ("BEGUMPET", "PARADISE", 40, "arterial"),
    ("BEGUMPET", "TANK_BUND", 42, "arterial"),
    ("PARADISE", "SEC_RWS", 32, "arterial"),
    ("PARADISE", "TANK_BUND", 38, "arterial"),
    ("SEC_RWS", "MUSHEERABAD", 34, "arterial"),
    ("SEC_RWS", "TARNAKA", 38, "arterial"),
    ("TANK_BUND", "KHAIRATABAD", 40, "arterial"),
    ("TANK_BUND", "HIMAYATNAGAR", 38, "arterial"),
    ("TANK_BUND", "RTC_XRD", 36, "arterial"),
    ("KHAIRATABAD", "LAKDIKAPUL", 34, "arterial"),
    ("LAKDIKAPUL", "NAMPALLY", 30, "arterial"),
    ("NAMPALLY", "ABIDS", 28, "local"),
    ("NAMPALLY", "HIMAYATNAGAR", 32, "arterial"),
    ("ABIDS", "KOTI", 28, "local"),
    ("ABIDS", "AFZALGUNJ", 28, "local"),
    ("KOTI", "HIMAYATNAGAR", 30, "arterial"),
    ("KOTI", "CHADERGHAT", 30, "arterial"),
    ("KOTI", "AFZALGUNJ", 28, "local"),
    ("AFZALGUNJ", "CHARMINAR", 24, "local"),
    ("AFZALGUNJ", "CHADERGHAT", 30, "local"),
    ("CHARMINAR", "CHADERGHAT", 26, "local"),
    ("CHADERGHAT", "DILSUKHNAGAR", 36, "arterial"),
    ("DILSUKHNAGAR", "LB_NAGAR", 40, "arterial"),
    ("LB_NAGAR", "UPPAL", 52, "highway"),
    ("UPPAL", "HABSIGUDA", 40, "arterial"),
    ("HABSIGUDA", "TARNAKA", 38, "arterial"),
    ("TARNAKA", "MUSHEERABAD", 35, "arterial"),
    ("MUSHEERABAD", "RTC_XRD", 32, "arterial"),
    ("RTC_XRD", "HIMAYATNAGAR", 30, "arterial"),
    ("CHADERGHAT", "RTC_XRD", 32, "arterial"),
    ("HABSIGUDA", "DILSUKHNAGAR", 42, "arterial"),
]

_ROAD_GRAPH: Optional[nx.Graph] = None


def get_road_graph() -> nx.Graph:
    global _ROAD_GRAPH
    if _ROAD_GRAPH is not None:
        return _ROAD_GRAPH
    g = nx.Graph()
    for node_id, (lat, lng, label) in ROAD_NODES.items():
        g.add_node(node_id, lat=lat, lng=lng, label=label)
    for u, v, speed_kmh, road_class in ROAD_EDGES:
        lat1, lng1, _ = ROAD_NODES[u]
        lat2, lng2, _ = ROAD_NODES[v]
        # Road curvature factor ~1.18 over straight-line Haversine
        dist_km = round(haversine_km(lat1, lng1, lat2, lng2) * 1.18, 3)
        travel_time_min = round((dist_km / max(speed_kmh, 5.0)) * 60.0, 2)
        g.add_edge(
            u,
            v,
            distance_km=dist_km,
            travel_time_min=travel_time_min,
            speed_kmh=speed_kmh,
            road_class=road_class,
        )
    _ROAD_GRAPH = g
    return g


def _nearest_node(g: nx.Graph, lat: float, lng: float) -> tuple[str, float]:
    best_id = ""
    best_d = float("inf")
    for nid, attrs in g.nodes(data=True):
        d = haversine_km(lat, lng, attrs["lat"], attrs["lng"])
        if d < best_d:
            best_d = d
            best_id = nid
    return best_id, round(best_d, 3)


def compute_dijkstra_route(
    origin_lat: float,
    origin_lng: float,
    dest_lat: float,
    dest_lng: float,
    edge_weight_type: str = "travel_time_min",
) -> dict:
    """Computes shortest path using NetworkX Dijkstra over the local road graph."""
    g = get_road_graph()
    weight = edge_weight_type if edge_weight_type in ("distance_km", "travel_time_min") else "travel_time_min"
    start_node, start_snap_km = _nearest_node(g, origin_lat, origin_lng)
    end_node, end_snap_km = _nearest_node(g, dest_lat, dest_lng)

    path_nodes = nx.dijkstra_path(g, source=start_node, target=end_node, weight=weight)
    total_dist_km = round(start_snap_km + end_snap_km, 3)
    # Local connector assumption: 25 km/h
    total_time_min = round(((start_snap_km + end_snap_km) / 25.0) * 60.0, 2)

    polyline: list[list[float]] = [[round(origin_lat, 6), round(origin_lng, 6)]]
    waypoints: list[dict] = []
    for idx, nid in enumerate(path_nodes):
        attrs = g.nodes[nid]
        polyline.append([attrs["lat"], attrs["lng"]])
        waypoints.append({"node": nid, "name": attrs["label"], "lat": attrs["lat"], "lng": attrs["lng"]})
        if idx > 0:
            edge = g[path_nodes[idx - 1]][nid]
            total_dist_km += edge["distance_km"]
            total_time_min += edge["travel_time_min"]
    polyline.append([round(dest_lat, 6), round(dest_lng, 6)])

    return {
        "routing_engine": "dijkstra_local",
        "edge_weight_type": weight,
        "distance_km": round(total_dist_km, 3),
        "estimated_time_min": round(total_time_min, 2),
        "is_live_traffic": False,
        "disclaimer": THEORETICAL_DISCLAIMER,
        "polyline_json": polyline,
        "waypoints_json": waypoints,
    }


def _try_osrm_route(
    origin_lat: float, origin_lng: float, dest_lat: float, dest_lng: float
) -> Optional[dict]:
    settings = get_settings()
    url = (
        f"{settings.osrm_base_url.rstrip('/')}/route/v1/driving/"
        f"{origin_lng},{origin_lat};{dest_lng},{dest_lat}?overview=full&geometries=geojson"
    )
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()
        routes = data.get("routes") or []
        if not routes:
            return None
        r = routes[0]
        coords = r["geometry"]["coordinates"]  # [lng, lat]
        polyline = [[round(c[1], 6), round(c[0], 6)] for c in coords]
        return {
            "routing_engine": "osrm",
            "edge_weight_type": "travel_time_min",
            "distance_km": round(r["distance"] / 1000.0, 3),
            "estimated_time_min": round(r["duration"] / 60.0, 2),
            "is_live_traffic": False,
            "disclaimer": OSRM_DISCLAIMER,
            "polyline_json": polyline,
            "waypoints_json": [
                {"name": "Origin", "lat": origin_lat, "lng": origin_lng},
                {"name": "Destination", "lat": dest_lat, "lng": dest_lng},
            ],
        }
    except Exception as exc:
        logger.info("OSRM route unavailable (%s); falling back to local Dijkstra.", exc)
        return None


def compute_and_save_route(
    db: Session,
    *,
    accident: Accident,
    resource_type: str,
    resource_id: Optional[int],
    edge_weight_type: str = "travel_time_min",
    prefer_osrm: bool = False,
    actor_user_id: Optional[int] = None,
) -> EmergencyRoute:
    if resource_type == "hospital":
        rid = resource_id or accident.selected_hospital_id
        target = db.get(Hospital, rid) if rid else None
        if not target:
            raise ValueError("Target hospital not found or not selected")
        origin_lat, origin_lng = accident.latitude, accident.longitude
        dest_lat, dest_lng = target.latitude, target.longitude
    elif resource_type == "ambulance":
        rid = resource_id or accident.selected_ambulance_id
        target = db.get(Ambulance, rid) if rid else None
        if not target:
            raise ValueError("Target ambulance not found or not selected")
        origin_lat, origin_lng = target.latitude, target.longitude
        dest_lat, dest_lng = accident.latitude, accident.longitude
    elif resource_type == "police":
        rid = resource_id or accident.selected_police_id
        target = db.get(PoliceStation, rid) if rid else None
        if not target:
            raise ValueError("Target police station not found or not selected")
        origin_lat, origin_lng = target.latitude, target.longitude
        dest_lat, dest_lng = accident.latitude, accident.longitude
    else:
        raise ValueError(f"Unsupported resource_type: {resource_type}")

    route_data = None
    settings = get_settings()
    if prefer_osrm or settings.osrm_enabled:
        route_data = _try_osrm_route(origin_lat, origin_lng, dest_lat, dest_lng)
    if route_data is None:
        route_data = compute_dijkstra_route(
            origin_lat, origin_lng, dest_lat, dest_lng, edge_weight_type=edge_weight_type
        )
        if prefer_osrm or settings.osrm_enabled:
            route_data["routing_engine"] = "osrm_fallback_dijkstra"

    route = EmergencyRoute(
        accident_id=accident.id,
        resource_type=resource_type,
        resource_id=rid,
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        dest_lat=dest_lat,
        dest_lng=dest_lng,
        routing_engine=route_data["routing_engine"],
        edge_weight_type=route_data["edge_weight_type"],
        distance_km=route_data["distance_km"],
        estimated_time_min=route_data["estimated_time_min"],
        is_live_traffic=route_data["is_live_traffic"],
        disclaimer=route_data["disclaimer"],
        polyline_json=route_data["polyline_json"],
        waypoints_json=route_data["waypoints_json"],
        created_by=actor_user_id,
    )
    db.add(route)
    db.commit()
    db.refresh(route)
    return route
