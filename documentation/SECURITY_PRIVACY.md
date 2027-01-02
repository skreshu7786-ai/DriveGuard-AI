# Security & Privacy Controls

1. **Passwords:** Hashed exclusively with `bcrypt` (cost factor 12). Never returned in API responses or logs.
2. **JWT Authentication:** Signed with `JWT_SECRET_KEY` from environment variables. Production startup refuses to run without a strong secret (`>=16` chars).
3. **RBAC:** Server-side role checks (`driver`, `responder`, `admin`) enforced on every sensitive endpoint. Drivers can only view their own vehicles, monitoring records, incidents, and notifications.
4. **ESP32 Device Auth:** Device keys (`X-Device-Key`) are generated with `secrets.token_urlsafe(24)` and stored only as SHA-256 digests (`vehicles.api_key_hash`).
5. **Evidence Protection:** Uploaded camera/accident files are stored outside public static directories, validated by MIME type and max upload size, hashed with SHA-256, guarded against path traversal, and served only through authorized API endpoints.
6. **Data Retention:** Configurable retention horizons (`sensor_readings_days`, `monitoring_records_days`, `evidence_days`) executable via `POST /api/admin/retention/cleanup` (supports `dry_run=true`).
7. **Frontend Hygiene:** Zero API keys, database URLs, or passwords exist in frontend bundles.
