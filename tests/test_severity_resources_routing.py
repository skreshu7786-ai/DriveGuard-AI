"""Severity assessment, Haversine lookup, resource availability gating, and Dijkstra routing tests."""
from app.services.geo_resources import haversine_km
from app.services.routing_service import compute_dijkstra_route
from app.services.severity_engine import assess_preliminary_severity


def test_haversine_known_distance():
    # ~111.19 km per degree of latitude
    d = haversine_km(17.0, 78.0, 18.0, 78.0)
    assert 110.5 <= d <= 111.8


def test_severity_explainability_and_disclaimer():
    lvl, score, exp = assess_preliminary_severity(
        peak_accel_g=7.2,
        peak_gyro_dps=245.0,
        speed_at_impact_kmh=90.0,
        vision_score=0.82,
        reported_injuries=2,
        accident_confidence=0.86,
    )
    assert lvl == "high"
    assert score >= 75
    assert "NOT A MEDICAL DIAGNOSIS" in exp["disclaimer"]
    assert len(exp["factors"]) == 5


def test_unavailable_resources_blocked_on_override(client, responder_headers):
    hospitals = client.get("/api/resources/hospitals", headers=responder_headers).json()
    unavail_h = next(h for h in hospitals if h["status"] == "unavailable")
    ambulances = client.get("/api/resources/ambulances", headers=responder_headers).json()
    maint_a = next(a for a in ambulances if a["status"] == "maintenance")
    accidents = client.get("/api/accidents", headers=responder_headers).json()
    aid = accidents[0]["id"]

    r1 = client.post(
        f"/api/resources/accidents/{aid}/override",
        headers=responder_headers,
        json={"hospital_id": unavail_h["id"], "reason": "Testing unavailable gate"},
    )
    assert r1.status_code == 400

    r2 = client.post(
        f"/api/resources/accidents/{aid}/override",
        headers=responder_headers,
        json={"ambulance_id": maint_a["id"], "reason": "Testing maintenance gate"},
    )
    assert r2.status_code == 400


def test_dijkstra_routing_weights_and_disclaimer(client, responder_headers):
    r_time = compute_dijkstra_route(17.4401, 78.3489, 17.4239, 78.5037, "travel_time_min")
    r_dist = compute_dijkstra_route(17.4401, 78.3489, 17.4239, 78.5037, "distance_km")
    assert r_time["distance_km"] > 0
    assert r_time["estimated_time_min"] > 0
    assert r_time["is_live_traffic"] is False
    assert "THEORETICAL SHORTEST PATH" in r_time["disclaimer"]
    assert len(r_time["polyline_json"]) >= 3
    assert r_dist["distance_km"] <= r_time["distance_km"] + 0.05

    api_res = client.get(
        "/api/routing/preview?origin_lat=17.4401&origin_lng=78.3489&dest_lat=17.4268&dest_lng=78.4576",
        headers=responder_headers,
    )
    assert api_res.status_code == 200
    assert api_res.json()["routing_engine"] == "dijkstra_local"
