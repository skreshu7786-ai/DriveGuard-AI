# API Guide — DriveGuard AI-IoT

Interactive OpenAPI/Swagger documentation is served live by FastAPI at:
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

## Core Router Groups
| Prefix | Purpose | Auth |
|--------|---------|------|
| `/api/health` | Service, DB dialect & WS health | Public |
| `/api/auth` | Register, login, logout, current user | Public / JWT |
| `/api/drivers` | Driver profiles & emergency contacts | JWT (owner/admin/responder) |
| `/api/vehicles` | Vehicle CRUD & ESP32 API key rotation | JWT (owner/admin) |
| `/api/monitoring` | Frame analysis, EAR/CNN/YOLO status, thresholds, history | JWT |
| `/api/sensors` | ESP32 REST ingestion, batch ingest, simulator, telemetry history | JWT or `X-Device-Key` |
| `/api/accidents` | Fusion detection, list/detail, status workflow, false-alarm cancel, secured evidence | JWT + RBAC |
| `/api/severity` | Preliminary triage breakdown, recalculate, responder review | JWT + RBAC |
| `/api/resources` | Haversine nearby search, auto-select, override, hospitals/ambulances/police CRUD | JWT + RBAC |
| `/api/routing` | Road graph metadata, Dijkstra preview, route compute (Dijkstra/OSRM) | JWT |
| `/api/notifications` | Gateway status, history, mark read, retry, resend | JWT + RBAC |
| `/api/analytics` | DB-computed summary metrics & CSV report download | Responder / Admin |
| `/api/admin` | Users, system configs, AI model evaluation reports, retention cleanup | Admin (models: Admin/Responder) |
| `/ws/live?token=JWT` | Real-time telemetry, warnings, accident alerts & cancellations | JWT query param |
