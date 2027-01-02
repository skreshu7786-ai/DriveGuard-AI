"""Driver monitoring service: MediaPipe FaceLandmarker EAR/MAR/Head-Pose, Eye-State CNN, and YOLO detection.

Strict honesty rule:
- Real EAR, MAR, eye/mouth detection flags, head pose, and alertness index are computed
  ONLY from real detected facial landmarks (MediaPipe FaceLandmarker).
- When no real facial landmark pipeline is available, ai_pipeline_status='offline' is returned
  and metrics are null — never fabricated from skin contours or random numbers, and never
  reported as 'normal'.
"""
from __future__ import annotations

import base64
import logging
import sys
import threading
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai_models.accident_cnn_inference import AccidentCNNClassifier  # noqa: E402
from ai_models.eye_state_inference import EyeStateClassifier  # noqa: E402
from ai_models.yolo_detector import YOLODetector  # noqa: E402
from app.config import get_settings  # noqa: E402

logger = logging.getLogger(__name__)

# MediaPipe FaceLandmarker indices
LEFT_EYE_IDX = [33, 160, 158, 133, 153, 144]
RIGHT_EYE_IDX = [362, 385, 387, 263, 373, 380]
# Outer mouth + inner vertical pairs: [left_corner, upper_l, upper_c, upper_r, right_corner, lower_r, lower_c, lower_l]
MOUTH_IDX = [61, 81, 13, 311, 291, 402, 14, 178]
# 6 landmarks for PnP head pose: nose tip, chin, left eye outer, right eye outer, left mouth, right mouth
POSE_IDX = [1, 152, 33, 263, 61, 291]
MODEL_3D_POINTS = np.array(
    [
        (0.0, 0.0, 0.0),          # Nose tip
        (0.0, -330.0, -65.0),     # Chin
        (-225.0, 170.0, -135.0),  # Left eye outer corner
        (225.0, 170.0, -135.0),   # Right eye outer corner
        (-150.0, -150.0, -125.0), # Left mouth corner
        (150.0, -150.0, -125.0),  # Right mouth corner
    ],
    dtype=np.float64,
)


def compute_ear(points: np.ndarray) -> float:
    """Computes Eye Aspect Ratio (EAR) from 6 (x, y) eye landmark points."""
    if len(points) != 6:
        return 0.0
    p1, p2, p3, p4, p5, p6 = points.astype(np.float64)
    vertical_1 = np.linalg.norm(p2 - p6)
    vertical_2 = np.linalg.norm(p3 - p5)
    horizontal = np.linalg.norm(p1 - p4)
    if horizontal < 1e-6:
        return 0.0
    return float((vertical_1 + vertical_2) / (2.0 * horizontal))


def compute_mar(points: np.ndarray) -> float:
    """Computes Mouth Aspect Ratio (MAR) from 8 (x, y) mouth landmark points.

    Formula: (|p1-p7| + |p2-p6| + |p3-p5|) / (2 * |p0-p4|)
    Closed mouth is typically ~0.05-0.25; wide yawn exceeds ~0.60.
    """
    if len(points) != 8:
        return 0.0
    p0, p1, p2, p3, p4, p5, p6, p7 = points.astype(np.float64)
    v1 = np.linalg.norm(p1 - p7)
    v2 = np.linalg.norm(p2 - p6)
    v3 = np.linalg.norm(p3 - p5)
    horizontal = np.linalg.norm(p0 - p4)
    if horizontal < 1e-6:
        return 0.0
    return float((v1 + v2 + v3) / (2.0 * horizontal))


def estimate_head_pose(
    pose_points_2d: np.ndarray, img_w: int, img_h: int
) -> tuple[Optional[float], Optional[float], Optional[float], Optional[list[float]]]:
    """Estimates (pitch, yaw, roll) in degrees and normalized nose-tip pose vector via solvePnP."""
    if len(pose_points_2d) != 6 or img_w <= 0 or img_h <= 0:
        return None, None, None, None
    focal = float(img_w)
    cam_matrix = np.array(
        [[focal, 0.0, img_w / 2.0], [0.0, focal, img_h / 2.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    dist_coeffs = np.zeros((4, 1), dtype=np.float64)
    ok, rvec, tvec = cv2.solvePnP(
        MODEL_3D_POINTS,
        pose_points_2d.astype(np.float64),
        cam_matrix,
        dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not ok:
        return None, None, None, None

    rmat, _ = cv2.Rodrigues(rvec)
    angles, *_ = cv2.RQDecomp3x3(rmat)
    # Normalize angle wraparound around ±180° for human frontal poses
    def _clamp_deg(val: float) -> float:
        a = float(val)
        if a > 90:
            a -= 180
        elif a < -90:
            a += 180
        return round(float(np.clip(a, -90.0, 90.0)), 1)

    pitch = _clamp_deg(angles[0])
    yaw = _clamp_deg(angles[1])
    roll = _clamp_deg(angles[2])

    nose_end_3d = np.array([(0.0, 0.0, 260.0)], dtype=np.float64)
    projected, _ = cv2.projectPoints(nose_end_3d, rvec, tvec, cam_matrix, dist_coeffs)
    tip_x = float(np.clip(projected[0][0][0] / img_w, 0.0, 1.0))
    tip_y = float(np.clip(projected[0][0][1] / img_h, 0.0, 1.0))
    return pitch, yaw, roll, [round(tip_x, 4), round(tip_y, 4)]


def compute_alertness_index(
    *,
    face_detected: bool,
    ai_pipeline_status: str,
    ear_avg: Optional[float],
    mar: Optional[float],
    head_pitch: Optional[float],
    head_yaw: Optional[float],
    consecutive_closed_frames: int,
    phone_detected: bool,
    thresholds: dict,
) -> Optional[float]:
    """Deterministically scores driver alertness 0-100. Returns None without valid detection."""
    if not face_detected or ai_pipeline_status == "offline":
        return None

    ear_thresh = float(thresholds.get("ear_closed_threshold", 0.22))
    mar_thresh = float(thresholds.get("mar_yawn_threshold", 0.60))
    yaw_thresh = float(thresholds.get("head_yaw_threshold_deg", 28.0))
    pitch_thresh = float(thresholds.get("head_pitch_threshold_deg", 22.0))

    score = 100.0
    if ear_avg is not None:
        if ear_avg < ear_thresh:
            deficit = min(1.0, (ear_thresh - ear_avg) / max(ear_thresh, 0.05))
            score -= 32.0 + deficit * 24.0
        elif ear_avg < ear_thresh + 0.04:
            score -= 10.0

    if consecutive_closed_frames > 0:
        score -= min(35.0, consecutive_closed_frames * 6.5)

    if mar is not None and mar >= mar_thresh:
        score -= 18.0
    elif mar is not None and mar >= mar_thresh * 0.82:
        score -= 7.0

    yaw_abs = abs(head_yaw) if head_yaw is not None else 0.0
    pitch_abs = abs(head_pitch) if head_pitch is not None else 0.0
    if yaw_abs >= yaw_thresh or pitch_abs >= pitch_thresh:
        score -= 22.0
    elif yaw_abs >= yaw_thresh * 0.72 or pitch_abs >= pitch_thresh * 0.72:
        score -= 8.0

    if phone_detected:
        score -= 30.0

    return round(float(np.clip(score, 0.0, 100.0)), 1)


def decode_base64_image(image_base64: str) -> np.ndarray:
    if not image_base64:
        raise ValueError("Empty image payload")
    payload = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
    raw = base64.b64decode(payload)
    if len(raw) > get_settings().max_upload_bytes:
        raise ValueError("Image exceeds maximum allowed upload size")
    arr = np.frombuffer(raw, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Unable to decode image bytes")
    return img


class DriverMonitoringEngine:
    def __init__(self) -> None:
        settings = get_settings()
        self.eye_cnn = EyeStateClassifier(settings.eye_cnn_keras_path, settings.eye_cnn_torch_path)
        self.accident_cnn = AccidentCNNClassifier(
            settings.accident_cnn_keras_path, settings.accident_cnn_torch_path
        )
        self.yolo = YOLODetector(settings.yolo_model_path)
        self._mp_lock = threading.Lock()

        self.face_landmarker = None
        self.landmark_backend = "unavailable"
        self._init_mediapipe_tasks(Path(settings.mediapipe_face_task_path))

    def _init_mediapipe_tasks(self, task_path: Path) -> None:
        if not task_path.exists():
            logger.warning("MediaPipe FaceLandmarker model missing at %s — AI pipeline offline.", task_path)
            return
        try:
            import mediapipe as mp  # type: ignore

            BaseOptions = mp.tasks.BaseOptions
            FaceLandmarker = mp.tasks.vision.FaceLandmarker
            FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
            VisionRunningMode = mp.tasks.vision.RunningMode

            options = FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(task_path)),
                running_mode=VisionRunningMode.IMAGE,
                num_faces=1,
            )
            self.face_landmarker = FaceLandmarker.create_from_options(options)
            self.landmark_backend = "mediapipe_tasks_facelandmarker"
            logger.info("Loaded MediaPipe FaceLandmarker from %s", task_path)
        except Exception as exc:
            logger.warning("MediaPipe FaceLandmarker unavailable (%s) — AI pipeline offline.", exc)
            self.face_landmarker = None
            self.landmark_backend = "unavailable"

    def _point_group_valid(self, pts: np.ndarray, w: int, h: int) -> bool:
        if len(pts) == 0:
            return False
        xs, ys = pts[:, 0], pts[:, 1]
        in_bounds = bool(np.all((xs >= -10) & (xs <= w + 10) & (ys >= -10) & (ys <= h + 10)))
        span_x = float(np.max(xs) - np.min(xs))
        return in_bounds and span_x >= 4.0

    def _analyze_with_mediapipe(self, bgr: np.ndarray, gray: np.ndarray) -> dict:
        import mediapipe as mp  # type: ignore

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        with self._mp_lock:
            result = self.face_landmarker.detect(mp_image)

        if not result.face_landmarks:
            return {
                "face_detected": False,
                "left_eye_detected": False,
                "right_eye_detected": False,
                "mouth_detected": False,
                "ear_left": None,
                "ear_right": None,
                "ear_avg": None,
                "mar": None,
                "head_pitch": None,
                "head_yaw": None,
                "head_roll": None,
                "landmarks_json": None,
                "crops": [],
            }

        lm = result.face_landmarks[0]
        left_pts = np.array([[lm[i].x * w, lm[i].y * h] for i in LEFT_EYE_IDX])
        right_pts = np.array([[lm[i].x * w, lm[i].y * h] for i in RIGHT_EYE_IDX])
        mouth_pts = np.array([[lm[i].x * w, lm[i].y * h] for i in MOUTH_IDX])
        pose_pts = np.array([[lm[i].x * w, lm[i].y * h] for i in POSE_IDX])

        left_ok = self._point_group_valid(left_pts, w, h)
        right_ok = self._point_group_valid(right_pts, w, h)
        mouth_ok = self._point_group_valid(mouth_pts, w, h)

        ear_l = round(compute_ear(left_pts), 4) if left_ok else None
        ear_r = round(compute_ear(right_pts), 4) if right_ok else None
        mar = round(compute_mar(mouth_pts), 4) if mouth_ok else None
        valid_ears = [v for v in (ear_l, ear_r) if v is not None]
        ear_avg = round(float(np.mean(valid_ears)), 4) if valid_ears else None

        pitch, yaw, roll, pose_tip = estimate_head_pose(pose_pts, w, h)

        crops: list[np.ndarray] = []
        for ok, pts in ((left_ok, left_pts), (right_ok, right_pts)):
            if not ok:
                continue
            x1 = max(0, int(np.min(pts[:, 0])) - 8)
            y1 = max(0, int(np.min(pts[:, 1])) - 8)
            x2 = min(w, int(np.max(pts[:, 0])) + 8)
            y2 = min(h, int(np.max(pts[:, 1])) + 8)
            if x2 > x1 and y2 > y1:
                crops.append(gray[y1:y2, x1:x2])

        all_x = [p.x for p in lm]
        all_y = [p.y for p in lm]
        bx1, bx2 = max(0.0, min(all_x)), min(1.0, max(all_x))
        by1, by2 = max(0.0, min(all_y)), min(1.0, max(all_y))

        def _norm_pts(idxs: list[int]) -> list[list[float]]:
            return [[round(float(np.clip(lm[i].x, 0.0, 1.0)), 4), round(float(np.clip(lm[i].y, 0.0, 1.0)), 4)] for i in idxs]

        landmarks_json = {
            "face_box": [round(bx1, 4), round(by1, 4), round(bx2 - bx1, 4), round(by2 - by1, 4)],
            "left_eye": _norm_pts(LEFT_EYE_IDX) if left_ok else [],
            "right_eye": _norm_pts(RIGHT_EYE_IDX) if right_ok else [],
            "mouth": _norm_pts(MOUTH_IDX) if mouth_ok else [],
            "nose": [round(float(np.clip(lm[1].x, 0.0, 1.0)), 4), round(float(np.clip(lm[1].y, 0.0, 1.0)), 4)],
            "pose_tip": pose_tip,
        }

        return {
            "face_detected": True,
            "left_eye_detected": left_ok,
            "right_eye_detected": right_ok,
            "mouth_detected": mouth_ok,
            "ear_left": ear_l,
            "ear_right": ear_r,
            "ear_avg": ear_avg,
            "mar": mar,
            "head_pitch": pitch,
            "head_yaw": yaw,
            "head_roll": roll,
            "landmarks_json": landmarks_json,
            "crops": crops,
        }

    def analyze_frame(
        self,
        *,
        image_base64: Optional[str],
        previous_closed_frames: int,
        thresholds: dict,
        simulated_mode: bool = False,
        simulated_ear: Optional[float] = None,
        simulated_mar: Optional[float] = None,
        simulated_yaw: Optional[float] = None,
        simulated_pitch: Optional[float] = None,
        simulated_roll: Optional[float] = None,
        simulated_face_detected: Optional[bool] = None,
        simulated_objects: Optional[list[str]] = None,
    ) -> dict:
        ear_thresh = float(thresholds.get("ear_closed_threshold", 0.22))
        mar_thresh = float(thresholds.get("mar_yawn_threshold", 0.60))
        yaw_thresh = float(thresholds.get("head_yaw_threshold_deg", 28.0))
        pitch_thresh = float(thresholds.get("head_pitch_threshold_deg", 22.0))
        drowsy_frames = int(thresholds.get("consecutive_closed_frames_drowsy", 3))
        critical_frames = int(thresholds.get("consecutive_closed_frames_critical", 6))
        yolo_conf = float(thresholds.get("yolo_confidence_threshold", 0.35))
        distraction_classes = set(thresholds.get("distraction_objects", ["cell phone"]))

        detected_objects: list[dict] = []
        yolo_backend = self.yolo.backend
        landmarks_json: Optional[dict] = None
        head_pitch: Optional[float] = None
        head_yaw: Optional[float] = None
        head_roll: Optional[float] = None
        mar: Optional[float] = None
        left_eye_detected = False
        right_eye_detected = False
        mouth_detected = False

        if simulated_mode:
            ai_pipeline_status = "simulated"
            face_detected = True if simulated_face_detected is None else bool(simulated_face_detected)
            ear_avg = None if not face_detected else (0.31 if simulated_ear is None else round(float(simulated_ear), 4))
            ear_l = ear_r = ear_avg
            mar = None if not face_detected else (0.18 if simulated_mar is None else round(float(simulated_mar), 4))
            left_eye_detected = face_detected
            right_eye_detected = face_detected
            mouth_detected = face_detected
            head_yaw = 0.0 if not face_detected else round(float(simulated_yaw or 0.0), 1)
            head_pitch = 0.0 if not face_detected else round(float(simulated_pitch or 0.0), 1)
            head_roll = 0.0 if not face_detected else round(float(simulated_roll or 0.0), 1)
            if not face_detected:
                head_yaw = head_pitch = head_roll = None
            eye_label = "unknown" if not face_detected else ("closed" if (ear_avg or 0) < ear_thresh else "open")
            eye_conf = 0.0 if not face_detected else 0.85
            eye_backend = "simulated_input"
            landmark_backend = "simulated_input"
            yolo_backend = "simulated_input"
            source = "simulator"
            is_simulated = True
            for obj in simulated_objects or []:
                detected_objects.append({"label": obj, "confidence": 0.90, "source": "simulated_input"})
            camera_status = "simulated"
        else:
            if not image_base64:
                raise ValueError("image_base64 is required when simulated_mode is false")
            bgr = decode_base64_image(image_base64)
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            source = "webcam"
            is_simulated = False
            camera_status = "active"

            if self.face_landmarker is None:
                # Honest offline response: NEVER fabricate landmarks or return NORMAL
                return {
                    "camera_status": camera_status,
                    "ai_pipeline_status": "offline",
                    "face_detected": False,
                    "left_eye_detected": False,
                    "right_eye_detected": False,
                    "mouth_detected": False,
                    "landmark_backend": "unavailable",
                    "ear_left": None,
                    "ear_right": None,
                    "ear_avg": None,
                    "mar": None,
                    "head_pitch": None,
                    "head_yaw": None,
                    "head_roll": None,
                    "alertness_index": None,
                    "fatigue_status": "offline",
                    "landmarks_json": None,
                    "consecutive_closed_frames": 0,
                    "eye_state_label": "unknown",
                    "eye_state_confidence": None,
                    "eye_model_backend": self.eye_cnn.backend,
                    "drowsiness_status": "ai_pipeline_offline",
                    "distraction_status": "unknown",
                    "phone_detected": False,
                    "yolo_backend": yolo_backend,
                    "detected_objects": [],
                    "warning_message": "AI PIPELINE OFFLINE: MediaPipe FaceLandmarker model is unavailable. Cannot calculate real EAR/MAR landmarks.",
                    "source": source,
                    "is_simulated": False,
                }

            ai_pipeline_status = "online"
            res = self._analyze_with_mediapipe(bgr, gray)
            face_detected = res["face_detected"]
            left_eye_detected = res["left_eye_detected"]
            right_eye_detected = res["right_eye_detected"]
            mouth_detected = res["mouth_detected"]
            ear_l = res["ear_left"]
            ear_r = res["ear_right"]
            ear_avg = res["ear_avg"]
            mar = res["mar"]
            head_pitch = res["head_pitch"]
            head_yaw = res["head_yaw"]
            head_roll = res["head_roll"]
            landmarks_json = res["landmarks_json"]
            crops = res["crops"]
            landmark_backend = self.landmark_backend

            # Eye-state CNN inference on real detected eye crops
            if crops:
                preds = [self.eye_cnn.predict_eye_crop(c) for c in crops]
                closed_votes = sum(1 for p in preds if p[0] == "closed")
                eye_label = "closed" if closed_votes >= (len(preds) / 2.0) else "open"
                eye_conf = round(float(np.mean([p[1] for p in preds])), 4)
                eye_backend = preds[0][2]
            else:
                eye_label = "unknown"
                eye_conf = None
                eye_backend = self.eye_cnn.backend

            # YOLO distraction/object detection (honest: empty list if unavailable)
            detected_objects, yolo_backend = self.yolo.detect(bgr, conf_threshold=yolo_conf)

        # Evaluate prolonged eye closure, yawning, head pose distraction & face-not-detected
        warnings: list[str] = []
        yawning = mar is not None and mar >= mar_thresh
        head_distracted = (
            (head_yaw is not None and abs(head_yaw) >= yaw_thresh)
            or (head_pitch is not None and abs(head_pitch) >= pitch_thresh)
        )
        phone_detected = any(d["label"] in distraction_classes for d in detected_objects)

        if not face_detected:
            consecutive = previous_closed_frames
            drowsiness_status = "face_not_detected"
            fatigue_status = "no_face"
            warnings.append("NO FACE: Driver face not detected — check camera angle and lighting.")
        else:
            # Prefer real landmark EAR directly when valid; combine CNN vote only when strongly confident
            is_closed = (ear_avg is not None and ear_avg < ear_thresh) or (
                ear_avg is None and eye_label == "closed" and (eye_conf or 0) >= 0.70
            )
            consecutive = previous_closed_frames + 1 if is_closed else 0
            if consecutive >= critical_frames:
                drowsiness_status = "critical_drowsiness"
                fatigue_status = "critical_fatigue"
                warnings.append(
                    f"CRITICAL FATIGUE: Eyes closed for {consecutive} consecutive frames (EAR={ear_avg})."
                )
            elif consecutive >= drowsy_frames:
                drowsiness_status = "drowsy"
                fatigue_status = "fatigued"
                warnings.append(
                    f"Drowsiness warning: Prolonged eye closure ({consecutive} frames, EAR={ear_avg})."
                )
            elif yawning:
                drowsiness_status = "drowsy"
                fatigue_status = "mild_fatigue"
                warnings.append(f"Fatigue cue: Yawn / elevated mouth opening detected (MAR={mar}).")
            else:
                drowsiness_status = "normal"
                fatigue_status = "mild_fatigue" if (head_distracted or phone_detected) else "alert"

        if phone_detected:
            distraction_status = "phone_detected"
            warnings.append("Driver distraction detected: mobile phone / prohibited object in view.")
        elif not face_detected:
            distraction_status = "unknown"
        elif head_distracted:
            distraction_status = "head_turned"
            warnings.append(
                f"Head pose off-center (Yaw={head_yaw}°, Pitch={head_pitch}°) — eyes off road."
            )
        else:
            distraction_status = "attentive"

        alertness_index = compute_alertness_index(
            face_detected=face_detected,
            ai_pipeline_status=ai_pipeline_status,
            ear_avg=ear_avg,
            mar=mar,
            head_pitch=head_pitch,
            head_yaw=head_yaw,
            consecutive_closed_frames=consecutive,
            phone_detected=phone_detected,
            thresholds=thresholds,
        )

        return {
            "camera_status": camera_status,
            "ai_pipeline_status": ai_pipeline_status,
            "face_detected": face_detected,
            "left_eye_detected": left_eye_detected,
            "right_eye_detected": right_eye_detected,
            "mouth_detected": mouth_detected,
            "landmark_backend": landmark_backend,
            "ear_left": ear_l,
            "ear_right": ear_r,
            "ear_avg": ear_avg,
            "mar": mar,
            "head_pitch": head_pitch,
            "head_yaw": head_yaw,
            "head_roll": head_roll,
            "alertness_index": alertness_index,
            "fatigue_status": fatigue_status,
            "landmarks_json": landmarks_json,
            "consecutive_closed_frames": consecutive,
            "eye_state_label": eye_label,
            "eye_state_confidence": eye_conf,
            "eye_model_backend": eye_backend,
            "drowsiness_status": drowsiness_status,
            "distraction_status": distraction_status,
            "phone_detected": phone_detected,
            "yolo_backend": yolo_backend,
            "detected_objects": detected_objects,
            "warning_message": " | ".join(warnings) if warnings else None,
            "source": source,
            "is_simulated": is_simulated,
        }

    def models_status(self) -> dict:
        return {
            "ai_pipeline_online": self.face_landmarker is not None,
            "landmark_detector": {
                "active_backend": self.landmark_backend,
                "mediapipe_loaded": self.face_landmarker is not None,
                "capabilities": [
                    "6-point Left/Right Eye Aspect Ratio (EAR)",
                    "8-point Mouth Aspect Ratio (MAR)",
                    "6-point PnP Head Pose (Pitch/Yaw/Roll)",
                    "Live HUD Landmark Overlay",
                ]
                if self.face_landmarker is not None
                else [],
                "limitations": (
                    "Single-face MediaPipe FaceLandmarker active; heavy occlusion, strong IR glare, "
                    "dark sunglasses, or extreme profile angles may cause NO FACE states."
                    if self.face_landmarker is not None
                    else "MediaPipe face_landmarker.task missing or failed to load. AI pipeline is OFFLINE."
                ),
            },
            "eye_state_cnn": self.eye_cnn.status(),
            "accident_cnn": self.accident_cnn.status(),
            "yolo_object_detector": self.yolo.status(),
        }


_engine_singleton: Optional[DriverMonitoringEngine] = None
_engine_lock = threading.Lock()


def get_monitoring_engine() -> DriverMonitoringEngine:
    global _engine_singleton
    if _engine_singleton is None:
        with _engine_lock:
            if _engine_singleton is None:
                _engine_singleton = DriverMonitoringEngine()
    return _engine_singleton
