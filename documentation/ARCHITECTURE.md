# System Architecture — DriveGuard AI-IoT

```text
+-------------------+        HTTPS/REST (+X-Device-Key)       +-----------------------------+
| ESP32 + MPU6050   | --------------------------------------> | FastAPI Backend             |
| + NEO-6M GPS      |        or iot/hardware_simulator.py     | - Auth / JWT / RBAC         |
+-------------------+                                         | - Driver Monitoring Engine  |
                                                              | - Time-Window Sensor Filter |
+-------------------+        REST / Base64 Frame              | - Multimodal Fusion Engine  |
| Driver Webcam     | --------------------------------------> | - Severity Triage Rules     |
| (Browser MediaAPI)|                                         | - Haversine Resource Engine |
+-------------------+                                         | - NetworkX Dijkstra + OSRM  |
                                                              | - Notification Dispatcher   |
+-------------------+        JWT REST + Authenticated WS      +--------------+--------------+
| React + Vite +    | <=====================================>                |
| Tailwind + Leaflet|        /api/*  and  /ws/live                           v
+-------------------+                                         +-----------------------------+
                                                              | PostgreSQL 18 (15 tables)   |
                                                              | + Secured Evidence Store    |
                                                              +-----------------------------+
```

## Real Hardware vs Simulated vs External Credentials
- **Fully Functional Locally:** Auth/JWT/RBAC, 15-table PostgreSQL schema + Alembic migrations, webcam OpenCV Haar eye/face detection, PyTorch bootstrap CNN inference (eye-state & accident), time-window MPU6050 anomaly filtering, multimodal fusion & deduplication, explainable severity triage, Haversine resource search & intelligent selection, NetworkX Dijkstra routing, WebSocket + in-app notifications, DB-computed analytics + CSV export, React role-based dashboards.
- **Requires Physical Hardware:** Live MPU6050 + NEO-6M GPS telemetry (use `iot/esp32_firmware/driveguard_esp32.ino`; simulated via UI or `iot/hardware_simulator.py` when absent).
- **Requires Optional External Credentials / Packages:**
  - `tensorflow`/`keras` + real labeled datasets (`MRL Eye`, `CCD`) for production CNN weights.
  - `ultralytics` + `yolov8n.pt` weights for live YOLO phone/object detection.
  - `face_landmarker.task` for MediaPipe 6-point EAR landmarks (otherwise uses OpenCV Haar fallback).
  - SMTP credentials (`SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) for real email delivery.
  - Twilio or SMS webhook credentials (`SMS_PROVIDER`) for real SMS delivery.
  - `OSRM_ENABLED=true` for road-snapped OSM driving geometry (otherwise uses local NetworkX Dijkstra).
  - MQTT broker (`paho-mqtt`) if switching ESP32 from REST to MQTT.
