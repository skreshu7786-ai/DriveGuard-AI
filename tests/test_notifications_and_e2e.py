"""Notifications honesty, false-alarm cancellation, analytics, CSV, and E2E workflow tests."""


def test_notification_gateways_honestly_unconfigured(client, responder_headers):
    gs = client.get("/api/notifications/gateway-status", headers=responder_headers)
    assert gs.status_code == 200
    data = gs.json()
    assert data["email_smtp"]["configured"] is False
    assert data["sms_gateway"]["configured"] is False

    notifs = client.get("/api/notifications?channel=sms", headers=responder_headers).json()
    assert any(n["status"] == "unconfigured" for n in notifs)
    assert not any(n["status"] == "delivered" for n in notifs)


def test_end_to_end_incident_lifecycle_and_analytics(client, admin_headers, responder_headers):
    # Pick INC-DEMO-0001 and walk through workflow + severity review + false alarm cancel on another
    accs = client.get("/api/accidents", headers=responder_headers).json()
    target = next(a for a in accs if a["incident_code"] == "INC-DEMO-0001")
    tid = target["id"]

    # Confirm -> Dispatch -> Responding -> Arrived -> Resolved
    for st in ("confirmed", "dispatched", "responding", "arrived", "resolved"):
        resp = client.patch(
            f"/api/accidents/{tid}/status",
            headers=responder_headers,
            json={"status": st, "reason": f"E2E step {st}"},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == st

    # Severity review
    rev = client.put(
        f"/api/severity/{tid}/review",
        headers=responder_headers,
        json={"severity_level": "high", "reason": "Confirmed high impact by responder"},
    )
    assert rev.status_code == 200
    assert rev.json()["severity_level"] == "high"

    # Cancel a different active incident (if present) as false alarm
    other_active = [a for a in client.get("/api/accidents?active_only=true", headers=responder_headers).json()]
    if other_active:
        cancel = client.post(
            f"/api/accidents/{other_active[0]['id']}/cancel-false-alarm",
            headers=responder_headers,
            json={"reason": "Confirmed false trigger by driver phone check"},
        )
        assert cancel.status_code == 200
        assert cancel.json()["accident"]["status"] == "false_alarm"

    # Analytics & CSV computed from DB
    analytics = client.get("/api/analytics/summary", headers=responder_headers)
    assert analytics.status_code == 200
    summary = analytics.json()
    assert summary["totals"]["accidents"] >= 3
    assert len(summary["severity_distribution"]) == 3

    csv_resp = client.get("/api/analytics/export/accidents.csv", headers=responder_headers)
    assert csv_resp.status_code == 200
    assert "incident_code,status,event_type" in csv_resp.text
    assert "INC-DEMO-0001" in csv_resp.text

    # Admin retention dry-run & model evaluation report
    ret = client.post("/api/admin/retention/cleanup?dry_run=true", headers=admin_headers)
    assert ret.status_code == 200
    assert ret.json()["dry_run"] is True

    ms = client.get("/api/admin/models/status", headers=admin_headers)
    assert ms.status_code == 200
    assert ms.json()["evaluation_report"]["models"]["eye_state_cnn"]["is_synthetic_only"] is True
