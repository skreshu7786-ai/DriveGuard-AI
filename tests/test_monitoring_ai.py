"""Driver monitoring, EAR math, CNN inference, and YOLO honesty tests."""
import base64
import cv2
import numpy as np

from app.services.driver_monitoring import (
    compute_alertness_index,
    compute_ear,
    compute_mar,
    get_monitoring_engine,
)


def test_ear_open_vs_closed_geometry():
    open_eye = np.array([[0, 0], [1, 2], [2, 2], [4, 0], [2, -2], [1, -2]], dtype=np.float32)
    closed_eye = np.array([[0, 0], [1, 0.2], [2, 0.2], [4, 0], [2, -0.2], [1, -0.2]], dtype=np.float32)
    assert compute_ear(open_eye) > 0.35
    assert compute_ear(closed_eye) < 0.12


def test_mar_closed_vs_yawn_and_alertness_honesty():
    closed_mouth = np.array(
        [[0, 0], [1, 0.2], [2, 0.2], [3, 0.2], [4, 0], [3, -0.2], [2, -0.2], [1, -0.2]],
        dtype=np.float32,
    )
    yawn_mouth = np.array(
        [[0, 0], [1, 1.8], [2, 2.2], [3, 1.8], [4, 0], [3, -1.8], [2, -2.2], [1, -1.8]],
        dtype=np.float32,
    )
    assert compute_mar(closed_mouth) < 0.25
    assert compute_mar(yawn_mouth) > 0.60

    th = {"ear_closed_threshold": 0.22, "mar_yawn_threshold": 0.60, "head_yaw_threshold_deg": 28.0, "head_pitch_threshold_deg": 22.0}
    # Must return None when NO FACE or OFFLINE
    assert compute_alertness_index(
        face_detected=False, ai_pipeline_status="online", ear_avg=0.31, mar=0.15,
        head_pitch=0, head_yaw=0, consecutive_closed_frames=0, phone_detected=False, thresholds=th
    ) is None
    assert compute_alertness_index(
        face_detected=True, ai_pipeline_status="offline", ear_avg=0.31, mar=0.15,
        head_pitch=0, head_yaw=0, consecutive_closed_frames=0, phone_detected=False, thresholds=th
    ) is None
    # Attentive vs fatigued
    good = compute_alertness_index(
        face_detected=True, ai_pipeline_status="online", ear_avg=0.32, mar=0.16,
        head_pitch=2, head_yaw=3, consecutive_closed_frames=0, phone_detected=False, thresholds=th
    )
    tired = compute_alertness_index(
        face_detected=True, ai_pipeline_status="online", ear_avg=0.14, mar=0.72,
        head_pitch=25, head_yaw=10, consecutive_closed_frames=4, phone_detected=True, thresholds=th
    )
    assert good >= 95.0
    assert tired <= 25.0


def test_cnn_bootstrap_inference_executes():
    eng = get_monitoring_engine()
    dummy_eye = np.full((48, 48), 180, dtype=np.uint8)
    label, conf, backend = eng.eye_cnn.predict_eye_crop(dummy_eye)
    assert label in ("open", "closed")
    assert 0.0 <= conf <= 1.0
    assert backend in ("pytorch_cnn_bootstrap", "tensorflow_keras", "ear_heuristic_fallback")

    dummy_scene = np.zeros((96, 96, 3), dtype=np.uint8)
    acc_label, acc_prob, acc_backend = eng.accident_cnn.predict_bgr_image(dummy_scene)
    assert acc_label in ("normal", "accident")
    assert 0.0 <= acc_prob <= 1.0
    assert acc_backend in ("pytorch_cnn_bootstrap", "tensorflow_keras", "cv_edge_heuristic_fallback")


def test_monitoring_drowsiness_distraction_and_face_missing(client, driver_headers):
    # Reset consecutive counter via attentive frame
    r0 = client.post(
        "/api/monitoring/analyze-frame",
        headers=driver_headers,
        json={"simulated_mode": True, "simulated_face_detected": True, "simulated_ear": 0.31},
    )
    assert r0.status_code == 200
    assert r0.json()["drowsiness_status"] == "normal"

    # 3 consecutive closed-eye frames -> drowsy
    last = None
    for _ in range(3):
        last = client.post(
            "/api/monitoring/analyze-frame",
            headers=driver_headers,
            json={"simulated_mode": True, "simulated_face_detected": True, "simulated_ear": 0.13},
        )
        assert last.status_code == 200
    assert last.json()["drowsiness_status"] in ("drowsy", "critical_drowsiness")
    assert last.json()["is_simulated"] is True

    # Phone distraction
    ph = client.post(
        "/api/monitoring/analyze-frame",
        headers=driver_headers,
        json={
            "simulated_mode": True,
            "simulated_face_detected": True,
            "simulated_ear": 0.29,
            "simulated_objects": ["cell phone"],
        },
    )
    assert ph.status_code == 200
    assert ph.json()["phone_detected"] is True
    assert ph.json()["distraction_status"] == "phone_detected"

    # Face not detected
    nf = client.post(
        "/api/monitoring/analyze-frame",
        headers=driver_headers,
        json={"simulated_mode": True, "simulated_face_detected": False},
    )
    assert nf.status_code == 200
    assert nf.json()["drowsiness_status"] == "face_not_detected"


def test_webcam_blank_frame_handled_honestly(client, driver_headers):
    blank = np.zeros((240, 320, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", blank)
    assert ok
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    res = client.post(
        "/api/monitoring/analyze-frame",
        headers=driver_headers,
        json={"simulated_mode": False, "image_base64": b64},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["face_detected"] is False
    assert body["drowsiness_status"] == "face_not_detected"
    assert body["ai_pipeline_status"] == "online"
    assert body["alertness_index"] is None
    assert body["ear_avg"] is None
    assert body["mar"] is None
    assert body["left_eye_detected"] is False
    assert body["right_eye_detected"] is False
    assert body["mouth_detected"] is False
    assert body["is_simulated"] is False


def test_new_hud_overview_geofence_and_driver_crud(client, admin_headers, responder_headers):
    # Dashboard overview
    ov = client.get("/api/analytics/overview", headers=responder_headers)
    assert ov.status_code == 200, ov.text
    ov_data = ov.json()
    assert ov_data["totals"]["total_vehicles"] >= 2
    assert ov_data["ai_pipeline_online"] is True

    # Geofences
    gf = client.get("/api/routing/geofences", headers=responder_headers)
    assert gf.status_code == 200
    assert len(gf.json()["zones"]) >= 1

    # Acknowledge active incident
    accs = client.get("/api/accidents?active_only=true", headers=responder_headers).json()
    assert len(accs) >= 1
    ack = client.post(f"/api/accidents/{accs[0]['id']}/acknowledge", headers=responder_headers)
    assert ack.status_code == 200
    assert ack.json()["status"] == "confirmed"

    # Driver with-user create + delete
    drv = client.post(
        "/api/drivers/with-user",
        headers=admin_headers,
        json={
            "full_name": "Test Fleet Driver",
            "email": "test.fleet@driveguard-demo.com",
            "password": "Password@123!",
            "phone": "+91-90000-12345",
            "license_number": "TS99-TEST-7777",
            "blood_group": "B+",
        },
    )
    assert drv.status_code == 201, drv.text
    did = drv.json()["id"]
    rem = client.delete(f"/api/drivers/{did}", headers=admin_headers)
    assert rem.status_code == 204

    # Monitoring CSV export
    mcsv = client.get("/api/analytics/export/monitoring.csv", headers=responder_headers)
    assert mcsv.status_code == 200
    assert "ear_avg,mar,head_pitch" in mcsv.text
