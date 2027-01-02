from datetime import datetime, timedelta, timezone
from app.database import SessionLocal
from app.models import Accident
from app.routers.safety import find_overdue
from conftest import login_headers


def test_sos_cancel_medical_card_and_escalation(client, responder_headers):
    driver = login_headers(client, "driver@driveguard-demo.com", "Driver@123!")
    res = client.post("/api/safety/sos", headers=driver, json={"latitude": 17.4, "longitude": 78.4})
    assert res.status_code == 201, res.text
    incident = res.json()["id"]
    assert res.json()["cancel_seconds"] > 0
    assert client.post("/api/safety/sos", headers=driver, json={}).json()["id"] == incident
    assert client.get(f"/api/safety/{incident}/medical-card", headers=driver).status_code == 403
    assert client.get(f"/api/safety/{incident}/medical-card", headers=responder_headers).status_code == 200
    with SessionLocal() as db:
        db.get(Accident, incident).detected_at = datetime.now(timezone.utc) - timedelta(seconds=90)
        db.commit()
        assert incident in [a.id for a in find_overdue(db)]
        assert incident not in [a.id for a in find_overdue(db)]
    assert client.post(f"/api/safety/{incident}/im-ok", headers=driver).status_code == 409
    again = client.post(f"/api/accidents/{incident}/acknowledge", headers=responder_headers)
    assert again.status_code == 200


def test_service_desk_and_sos_merges_into_open_incident(client, responder_headers):
    driver = login_headers(client, "driver@driveguard-demo.com", "Driver@123!")
    first = client.post("/api/safety/sos", headers=driver, json={"latitude": 17.4, "longitude": 78.4}).json()["id"]
    assert client.post("/api/safety/sos", headers=driver, json={}).json()["id"] == first
    item = next(i for i in client.get("/api/safety/services", headers=responder_headers).json() if i["id"] == first)
    assert {s["state"] for s in item["services"]} == {"sent"}
    url = f"/api/safety/services/{first}/ambulance"
    assert client.post(url, headers=driver, json={"accept": True}).status_code == 403
    assert client.post(url, headers=responder_headers, json={"accept": False}).status_code == 200
    after = next(i for i in client.get("/api/safety/services", headers=responder_headers).json() if i["id"] == first)
    assert [s["name"] for s in after["services"] if s["kind"] == "ambulance"] != [s["name"] for s in item["services"] if s["kind"] == "ambulance"]
