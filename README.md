# Integrated AI-IoT Framework for Driver Monitoring, Accident Detection and Emergency Response (**DriveGuard AI-IoT**)

A complete, end-to-end full-stack web application built with **React + Vite + Tailwind CSS + Leaflet + Recharts**, **Python FastAPI**, **PostgreSQL + SQLAlchemy + Alembic**, **OpenCV + CNN (TensorFlow/Keras training + PyTorch bootstrap inference) + YOLO wrapper**, **NetworkX Dijkstra routing (+ optional OSRM)**, **WebSockets**, and **ESP32 + MPU6050 + NEO-6M GPS firmware**.

---

## Key Capabilities
1. **Authentication & RBAC:** `bcrypt` password hashing, `PyJWT` access tokens, protected routes, and role-based access for **Driver**, **Emergency Responder**, and **Administrator**.
2. **Driver Monitoring:** Browser webcam capture analyzed with OpenCV Haar cascades (or optional MediaPipe `FaceLandmarker` tasks model), Eye Aspect Ratio (EAR), prolonged eye-closure frame counter, face-not-detected handling, CNN eye-state classifier, and Ultralytics YOLO phone/object detector wrapper with configurable thresholds and documented limitations.
3. **IoT Sensor Ingestion & Simulator:** Authenticated `POST /api/sensors/ingest` endpoint supporting ESP32 `X-Device-Key` headers (SHA-256 hashed in DB), batch ingestion, idempotent `event_id` deduplication, connection health tracking, real Arduino firmware (`iot/esp32_firmware/driveguard_esp32.ino`), hardware wiring guide (`iot/WIRING_GUIDE.md`), and a clearly labeled simulation mode (`is_simulated=true`).
4. **Multimodal Accident Detection & Deduplication:** Time-window MPU6050 anomaly filtering prevents single spikes (e.g., potholes) from triggering false emergencies. Combines sensor telemetry and vision CNN scores using configurable fusion weights and deduplication windows. Saves hashed evidence files securely outside public static directories.
5. **Preliminary Severity Assessment:** Explainable rule-based triage (**Low / Medium / High**) with factor-by-factor scoring, mandatory non-medical disclaimer, and authorized responder review/override audit logs.
6. **GPS Tracking & Intelligent Resource Selection:** Haversine great-circle distance ranking over hospitals, ambulances, and police stations with availability gates (prevents selecting unavailable/0-bed resources), suitability scoring, and responder overrides.
7. **Route Optimization:** NetworkX **Dijkstra** algorithm over a 40-node OSM-aligned Hyderabad road graph supporting both `distance_km` and `travel_time_min` edge weights, plus optional OSRM driving geometry. Explicitly distinguishes theoretical shortest paths from live traffic-aware navigation.
8. **Notifications & Workflow:** Real-time WebSockets (`/ws/live`), persisted in-app alerts, SMTP email sender, extensible SMS gateway (`twilio` / `webhook`), retry handling, and authorized false-alarm cancellation (releasing assigned ambulances and cancelling queued notifications). Never falsely claims SMS/email delivery when unconfigured.
9. **Analytics, Admin & Reports:** Live DB-computed trends, severity distribution, hotspots, response times, drowsiness/distraction stats, resource utilization, false-alarm rate, downloadable CSV export, user/facility/vehicle management, ESP32 key rotation, AI evaluation viewer, and privacy data retention cleanup.

---

## Honest Feature Matrix
| Category | Details |
|----------|---------|
| **Works out of the box (local)** | Full React UI, FastAPI REST + WebSocket APIs, 15-table PostgreSQL schema & Alembic migration, bcrypt/JWT/RBAC, OpenCV Haar eye/face detection, synthetic-bootstrap PyTorch eye & accident CNN inference, time-window sensor filter, multimodal fusion, rule-based triage, Haversine resource selection, NetworkX Dijkstra routing, in-app/WS notifications, DB analytics & CSV export, automated tests. |
| **Requires physical hardware** | Live MPU6050 IMU + NEO-6M GPS streaming via `iot/esp32_firmware/driveguard_esp32.ino`. Without hardware, use the UI simulator or `python iot/hardware_simulator.py` (all packets clearly marked `SIMULATED`). |
| **Requires optional packages / datasets / credentials** | TensorFlow/Keras + real public datasets (`MRL Eye`, `CCD`) for production CNN weights; `ultralytics` + `yolov8n.pt` for live YOLO phone detection; MediaPipe `face_landmarker.task` for 6-point landmark EAR; SMTP credentials for real email; Twilio/Webhook credentials for real SMS; `OSRM_ENABLED=true` for OSM driving geometry; MQTT broker + `paho-mqtt` if switching from REST to MQTT. |

> **Dataset & Accuracy Transparency:** Ships **only** synthetic bootstrap weights (`ai_models/artifacts/*.pt`) to verify live neural-network inference execution. See `ai_models/artifacts/evaluation_report.json` (`"is_synthetic_only": true`). Real-world accuracy must be measured after retraining on real public datasets (`datasets/DATASET_PREPARATION.md`).

---

## Quick Start (Local Development)

### 1. Environment & PostgreSQL
```bash
cp .env.example .env
# Edit .env and set DATABASE_URL (PostgreSQL 16/18) and JWT_SECRET_KEY
createdb driveguard_ai_iot
```

### 2. Backend
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 4. Seeded Development Accounts (`SEED_DEMO_DATA=true`)
| Role | Email | Password |
|------|-------|----------|
| Administrator | `admin@driveguard-demo.com` | `Admin@12345!` |
| Emergency Responder | `responder@driveguard-demo.com` | `Responder@123!` |
| Driver | `driver@driveguard-demo.com` | `Driver@123!` |

*(Set `SEED_DEMO_DATA=false` and rotate all secrets before any production deployment.)*

### 5. Docker Compose (Optional)
```bash
docker compose up --build
```

### 6. Automated Tests
```bash
pytest tests -v
```
