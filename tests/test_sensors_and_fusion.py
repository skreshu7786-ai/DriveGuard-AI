"""IoT ESP32 ingestion, idempotency, time-window filtering, and deduplication tests."""
import secrets


def test_esp32_device_key_ingestion_and_idempotency(client):
    event_id = f"pytest-evt-{secrets.token_hex(4)}"
    payload = {
        "esp32_device_id": "ESP32-HYD-001",
        "event_id": event_id,
        "accel_x": 0.04,
        "accel_y": -0.02,
        "accel_z": 0.99,
        "gyro_x": 1.1,
        "gyro_y": 0.5,
        "gyro_z": -0.3,
        "latitude": 17.4240,
        "longitude": 78.4580,
        "speed_kmh": 45.0,
        "is_simulated": True,
        "source": "simulator",
    }
    bad = client.post("/api/sensors/ingest", json=payload, headers={"X-Device-Key": "wrong_key"})
    assert bad.status_code == 401

    good = client.post(
        "/api/sensors/ingest",
        json=payload,
        headers={"X-Device-Key": "demo_ESP32-HYD-001_key"},
    )
    assert good.status_code == 201, good.text
    assert good.json()["duplicate_event_ignored"] is False

    dup = client.post(
        "/api/sensors/ingest",
        json=payload,
        headers={"X-Device-Key": "demo_ESP32-HYD-001_key"},
    )
    assert dup.status_code == 201
    assert dup.json()["duplicate_event_ignored"] is True


def test_single_spike_does_not_confirm_accident(client, driver_headers):
    vehicles = client.get("/api/vehicles", headers=driver_headers).json()
    vid = vehicles[0]["id"]
    res = client.post(
        "/api/sensors/simulate",
        headers=driver_headers,
        json={"vehicle_id": vid, "scenario": "single_spike_false_positive", "samples": 5},
    )
    assert res.status_code == 200, res.text
    fusion = res.json()["fusion_result"]
    assert fusion["status"] != "confirmed"
    assert fusion["incident_created"] is False


def test_severe_collision_triggers_incident_and_deduplicates(client, admin_headers):
    # Use vehicle 2 so it doesn't collide with vehicle 1 seeded active demo incident
    vehicles = client.get("/api/vehicles", headers=admin_headers).json()
    v2 = vehicles[1]["id"]

    res1 = client.post(
        "/api/sensors/simulate",
        headers=admin_headers,
        json={
            "vehicle_id": v2,
            "scenario": "severe_collision",
            "samples": 6,
            "latitude": 17.4401,
            "longitude": 78.3489,
            "reported_injuries": 1,
            "vision_override_score": 0.85,
        },
    )
    assert res1.status_code == 200, res1.text
    f1 = res1.json()["fusion_result"]
    assert f1["incident_created"] is True
    assert f1["accident"]["severity_level"] == "high"
    assert f1["accident"]["selected_hospital_id"] is not None
    assert f1["accident"]["selected_ambulance_id"] is not None

    # Immediate repeat should be deduplicated
    res2 = client.post(
        "/api/sensors/simulate",
        headers=admin_headers,
        json={
            "vehicle_id": v2,
            "scenario": "severe_collision",
            "samples": 5,
            "latitude": 17.4402,
            "longitude": 78.3490,
            "vision_override_score": 0.88,
        },
    )
    assert res2.status_code == 200
    f2 = res2.json()["fusion_result"]
    assert f2["incident_created"] is False
    assert f2["deduplicated"] is True
