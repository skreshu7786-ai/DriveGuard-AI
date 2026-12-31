"""Pydantic v2 request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


RoleType = Literal["driver", "responder", "admin"]
IncidentStatus = Literal[
    "detected",
    "verification_required",
    "confirmed",
    "dispatched",
    "responding",
    "arrived",
    "resolved",
    "false_alarm",
]
SeverityLevel = Literal["low", "medium", "high"]
ResourceStatus = Literal["available", "busy", "unavailable"]
AmbulanceStatus = Literal[
    "available", "dispatched", "en_route", "on_scene", "maintenance", "unavailable"
]


# --- Auth & Users ---
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    role: Literal["driver"] = "driver"
    phone: Optional[str] = Field(default=None, max_length=32)
    license_number: Optional[str] = Field(default=None, max_length=64)
    blood_group: Optional[str] = Field(default=None, max_length=10)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: str
    phone: Optional[str] = None
    is_active: bool
    created_at: datetime


class UserAdminCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=150)
    password: str = Field(..., min_length=8, max_length=128)
    role: RoleType
    phone: Optional[str] = None
    is_active: bool = True


class UserAdminUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: Optional[RoleType] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut


# --- Drivers & Contacts ---
class EmergencyContactCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    relationship: str = Field(..., min_length=2, max_length=64)
    phone: str = Field(..., min_length=5, max_length=40)
    email: Optional[EmailStr] = None
    priority: int = Field(default=1, ge=1, le=10)
    notify_sms: bool = True
    notify_email: bool = True


class EmergencyContactOut(EmergencyContactCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    driver_id: int
    created_at: datetime


class DriverCreate(BaseModel):
    user_id: int
    license_number: str = Field(..., min_length=3, max_length=64)
    blood_group: Optional[str] = Field(default=None, max_length=10)
    medical_notes: Optional[str] = None
    status: str = "active"
    emergency_consent: bool = True


class DriverUpdate(BaseModel):
    license_number: Optional[str] = Field(default=None, min_length=3, max_length=64)
    blood_group: Optional[str] = Field(default=None, max_length=10)
    medical_notes: Optional[str] = None
    status: Optional[str] = None
    emergency_consent: Optional[bool] = None


class DriverOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    license_number: str
    blood_group: Optional[str] = None
    medical_notes: Optional[str] = None
    status: str
    emergency_consent: bool
    vehicle_count: int = 0
    created_at: datetime
    user: Optional[UserOut] = None


# --- Vehicles ---
class VehicleCreate(BaseModel):
    driver_id: Optional[int] = None
    plate_number: str = Field(..., min_length=3, max_length=32)
    make: str = Field(..., min_length=1, max_length=64)
    model: str = Field(..., min_length=1, max_length=64)
    year: int = Field(..., ge=1980, le=2035)
    color: Optional[str] = None
    vehicle_type: str = "sedan"
    esp32_device_id: str = Field(..., min_length=3, max_length=64)
    sim_mode: bool = True


class VehicleUpdate(BaseModel):
    driver_id: Optional[int] = None
    plate_number: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    year: Optional[int] = Field(default=None, ge=1980, le=2035)
    color: Optional[str] = None
    vehicle_type: Optional[str] = None
    sim_mode: Optional[bool] = None


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    driver_id: Optional[int] = None
    driver_name: Optional[str] = None
    driver_license: Optional[str] = None
    plate_number: str
    make: str
    model: str
    year: int
    color: Optional[str] = None
    vehicle_type: str
    esp32_device_id: str
    sim_mode: bool
    is_connected: bool
    last_seen_at: Optional[datetime] = None
    last_lat: Optional[float] = None
    last_lng: Optional[float] = None
    last_speed_kmh: Optional[float] = None
    created_at: datetime


# --- Sensors & IoT ---
class SensorReadingIngest(BaseModel):
    esp32_device_id: str = Field(..., min_length=3, max_length=64)
    event_id: Optional[str] = Field(default=None, max_length=128)
    accel_x: float = Field(..., ge=-50.0, le=50.0, description="Acceleration X in g")
    accel_y: float = Field(..., ge=-50.0, le=50.0, description="Acceleration Y in g")
    accel_z: float = Field(..., ge=-50.0, le=50.0, description="Acceleration Z in g")
    gyro_x: float = Field(..., ge=-3000.0, le=3000.0, description="Gyro X in deg/s")
    gyro_y: float = Field(..., ge=-3000.0, le=3000.0, description="Gyro Y in deg/s")
    gyro_z: float = Field(..., ge=-3000.0, le=3000.0, description="Gyro Z in deg/s")
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    speed_kmh: float = Field(default=0.0, ge=0.0, le=400.0)
    heading: Optional[float] = Field(default=None, ge=0.0, le=360.0)
    gps_valid: bool = True
    satellite_count: Optional[int] = Field(default=None, ge=0, le=60)
    battery_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    battery_voltage: Optional[float] = Field(default=None, ge=0.0, le=30.0)
    is_simulated: bool = False
    source: str = Field(default="esp32_rest", max_length=32)
    device_timestamp: Optional[datetime] = None

    @field_validator("longitude")
    @classmethod
    def check_coord_pair(cls, v, info):
        lat = info.data.get("latitude")
        if (lat is None) != (v is None):
            raise ValueError("Both latitude and longitude must be provided together or omitted.")
        return v


class SensorBatchIngest(BaseModel):
    readings: list[SensorReadingIngest] = Field(..., min_length=1, max_length=100)


class SimulatorRunRequest(BaseModel):
    vehicle_id: int
    scenario: Literal[
        "normal_driving",
        "harsh_braking",
        "single_spike_false_positive",
        "pothole_bump",
        "moderate_collision",
        "severe_collision",
        "rollover_crash",
    ] = "normal_driving"
    samples: int = Field(default=6, ge=1, le=30)
    latitude: float = Field(default=17.4239, ge=-90.0, le=90.0)
    longitude: float = Field(default=78.4483, ge=-180.0, le=180.0)
    reported_injuries: int = Field(default=0, ge=0, le=50)
    vision_override_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class SensorReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vehicle_id: int
    event_id: Optional[str] = None
    accel_x: float
    accel_y: float
    accel_z: float
    accel_magnitude_g: float
    gyro_x: float
    gyro_y: float
    gyro_z: float
    gyro_magnitude_dps: float
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    speed_kmh: float
    heading: Optional[float] = None
    gps_valid: bool
    satellite_count: Optional[int] = None
    battery_pct: Optional[float] = None
    battery_voltage: Optional[float] = None
    is_simulated: bool
    source: str
    is_anomalous: bool
    anomaly_flags: Optional[dict] = None
    device_timestamp: datetime
    server_timestamp: datetime


# --- Driver Monitoring ---
class MonitoringFrameRequest(BaseModel):
    driver_id: Optional[int] = None
    vehicle_id: Optional[int] = None
    image_base64: Optional[str] = None
    simulated_mode: bool = False
    simulated_ear: Optional[float] = Field(default=None, ge=0.0, le=0.6)
    simulated_mar: Optional[float] = Field(default=None, ge=0.0, le=1.5)
    simulated_yaw: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    simulated_pitch: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    simulated_roll: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    simulated_face_detected: Optional[bool] = None
    simulated_objects: Optional[list[str]] = None
    save_evidence: bool = False


class DriverMonitoringOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    driver_id: int
    vehicle_id: Optional[int] = None
    camera_status: str
    face_detected: bool
    landmark_backend: str
    ear_left: Optional[float] = None
    ear_right: Optional[float] = None
    ear_avg: Optional[float] = None
    mar: Optional[float] = None
    left_eye_detected: bool = False
    right_eye_detected: bool = False
    mouth_detected: bool = False
    head_pitch: Optional[float] = None
    head_yaw: Optional[float] = None
    head_roll: Optional[float] = None
    alertness_index: Optional[float] = None
    fatigue_status: str = "no_face"
    ai_pipeline_status: str = "online"
    landmarks_json: Optional[dict] = None
    consecutive_closed_frames: int
    eye_state_label: str
    eye_state_confidence: Optional[float] = None
    eye_model_backend: str
    drowsiness_status: str
    distraction_status: str
    phone_detected: bool
    yolo_backend: str
    detected_objects: Optional[list] = None
    warning_message: Optional[str] = None
    source: str
    is_simulated: bool
    created_at: datetime


# --- Resources ---
class HospitalCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    code: str = Field(..., min_length=2, max_length=32)
    address: str
    city: str = "Hyderabad"
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    phone: str
    email: Optional[EmailStr] = None
    trauma_level: int = Field(default=2, ge=1, le=3)
    has_icu: bool = True
    has_emergency_room: bool = True
    total_beds: int = Field(default=50, ge=0)
    available_beds: int = Field(default=10, ge=0)
    specialties: Optional[list[str]] = None
    status: ResourceStatus = "available"
    is_simulated_data: bool = True


class HospitalUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    trauma_level: Optional[int] = Field(default=None, ge=1, le=3)
    has_icu: Optional[bool] = None
    available_beds: Optional[int] = Field(default=None, ge=0)
    total_beds: Optional[int] = Field(default=None, ge=0)
    specialties: Optional[list[str]] = None
    status: Optional[ResourceStatus] = None


class HospitalOut(HospitalCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    distance_km: Optional[float] = None
    suitability_score: Optional[float] = None


class AmbulanceCreate(BaseModel):
    call_sign: str = Field(..., min_length=2, max_length=40)
    vehicle_plate: str = Field(..., min_length=3, max_length=32)
    hospital_id: Optional[int] = None
    ambulance_type: Literal["basic", "advanced", "icu"] = "advanced"
    paramedic_team: Optional[str] = None
    phone: str
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    status: AmbulanceStatus = "available"
    is_simulated_data: bool = True


class AmbulanceUpdate(BaseModel):
    hospital_id: Optional[int] = None
    ambulance_type: Optional[Literal["basic", "advanced", "icu"]] = None
    paramedic_team: Optional[str] = None
    phone: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    status: Optional[AmbulanceStatus] = None


class AmbulanceOut(AmbulanceCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    current_accident_id: Optional[int] = None
    distance_km: Optional[float] = None


class PoliceStationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    code: str = Field(..., min_length=2, max_length=32)
    address: str
    city: str = "Hyderabad"
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    phone: str
    jurisdiction: Optional[str] = None
    units_available: int = Field(default=3, ge=0)
    status: ResourceStatus = "available"
    is_simulated_data: bool = True


class PoliceStationUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    jurisdiction: Optional[str] = None
    units_available: Optional[int] = Field(default=None, ge=0)
    status: Optional[ResourceStatus] = None


class PoliceStationOut(PoliceStationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    distance_km: Optional[float] = None


# --- Accidents, Evidence, Severity, Routing ---
class AccidentFusionRequest(BaseModel):
    vehicle_id: int
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    sensor_reading_ids: Optional[list[int]] = None
    image_base64: Optional[str] = None
    reported_injuries: int = Field(default=0, ge=0, le=50)
    notes: Optional[str] = None
    is_simulated: bool = False
    simulated_vision_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class AccidentStatusUpdate(BaseModel):
    status: IncidentStatus
    reason: Optional[str] = None
    notes: Optional[str] = None


class FalseAlarmCancelRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class SeverityReviewRequest(BaseModel):
    severity_level: SeverityLevel
    reported_injuries: Optional[int] = Field(default=None, ge=0, le=50)
    reason: str = Field(..., min_length=3, max_length=500)


class ResourceOverrideRequest(BaseModel):
    hospital_id: Optional[int] = None
    ambulance_id: Optional[int] = None
    police_id: Optional[int] = None
    reason: str = Field(..., min_length=3, max_length=500)


class RouteComputeRequest(BaseModel):
    accident_id: int
    resource_type: Literal["hospital", "ambulance", "police"]
    resource_id: Optional[int] = None
    edge_weight_type: Literal["distance_km", "travel_time_min"] = "travel_time_min"
    prefer_osrm: bool = False


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    accident_id: int
    evidence_type: str
    original_filename: Optional[str] = None
    mime_type: Optional[str] = None
    sha256_hash: Optional[str] = None
    metadata_json: Optional[dict] = None
    vision_prediction: Optional[str] = None
    vision_confidence: Optional[float] = None
    yolo_detections: Optional[list] = None
    is_simulated: bool
    created_at: datetime


class EmergencyRouteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    accident_id: int
    resource_type: str
    resource_id: int
    origin_lat: float
    origin_lng: float
    dest_lat: float
    dest_lng: float
    routing_engine: str
    edge_weight_type: str
    distance_km: float
    estimated_time_min: float
    is_live_traffic: bool
    disclaimer: str
    polyline_json: list
    waypoints_json: Optional[list] = None
    created_at: datetime


class ResponseHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    accident_id: int
    action: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    previous_resource_json: Optional[dict] = None
    new_resource_json: Optional[dict] = None
    actor_user_id: Optional[int] = None
    actor_role: Optional[str] = None
    reason: Optional[str] = None
    details_json: Optional[dict] = None
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    accident_id: Optional[int] = None
    recipient_user_id: Optional[int] = None
    recipient_contact: Optional[str] = None
    channel: str
    status: str
    subject: str
    payload_json: dict
    error_message: Optional[str] = None
    retry_count: int
    max_retries: int
    external_message_id: Optional[str] = None
    is_read: bool
    sent_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None
    created_at: datetime


class AccidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    incident_code: str
    vehicle_id: int
    driver_id: Optional[int] = None
    vehicle_plate: Optional[str] = None
    esp32_device_id: Optional[str] = None
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None
    driver_blood_group: Optional[str] = None
    status: str
    event_type: str
    accident_confidence: float
    sensor_score: float
    vision_score: float
    fusion_weights: Optional[dict] = None
    latitude: float
    longitude: float
    peak_accel_g: float
    peak_gyro_dps: float
    speed_at_impact_kmh: float
    reported_injuries: int
    severity_level: str
    severity_score: float
    severity_explanation: Optional[dict] = None
    severity_reviewed_by: Optional[int] = None
    severity_reviewed_at: Optional[datetime] = None
    selected_hospital_id: Optional[int] = None
    selected_ambulance_id: Optional[int] = None
    selected_police_id: Optional[int] = None
    override_reason: Optional[str] = None
    is_simulated: bool
    detected_at: datetime
    verified_at: Optional[datetime] = None
    dispatched_at: Optional[datetime] = None
    arrived_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AccidentDetailOut(AccidentOut):
    vehicle: Optional[VehicleOut] = None
    selected_hospital: Optional[HospitalOut] = None
    selected_ambulance: Optional[AmbulanceOut] = None
    selected_police: Optional[PoliceStationOut] = None
    evidence: list[EvidenceOut] = []
    routes: list[EmergencyRouteOut] = []
    notifications: list[NotificationOut] = []
    history: list[ResponseHistoryOut] = []


class SystemConfigUpdate(BaseModel):
    value_json: dict[str, Any]
    description: Optional[str] = None


class GeofenceZone(BaseModel):
    id: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=2, max_length=120)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    radius_km: float = Field(..., gt=0.1, le=200.0)
    enabled: bool = True
    description: Optional[str] = None


class GeofenceConfigUpdate(BaseModel):
    zones: list[GeofenceZone]
