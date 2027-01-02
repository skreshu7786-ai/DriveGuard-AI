"""Ultralytics YOLO object detection wrapper for driver distraction & accident context."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

RELEVANT_CLASSES = {
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "bus",
    "truck",
    "cell phone",
    "cup",
    "bottle",
    "traffic light",
    "stop sign",
}


class YOLODetector:
    def __init__(self, model_path: str | Path) -> None:
        self.model_path = Path(model_path)
        self.backend = "unavailable"
        self.model: Any = None
        self.load_error: str | None = None
        self._load()

    def _load(self) -> None:
        if not self.model_path.exists():
            self.load_error = f"Weights file not found at {self.model_path}"
            return
        try:
            from ultralytics import YOLO  # type: ignore

            self.model = YOLO(str(self.model_path))
            self.backend = "ultralytics_yolo"
            logger.info("Loaded YOLO model from %s", self.model_path)
        except Exception as exc:
            self.load_error = str(exc)
            self.backend = "unavailable"
            logger.info("YOLO unavailable (%s); real object detection disabled.", exc)

    def detect(self, bgr_image: np.ndarray, conf_threshold: float = 0.35) -> tuple[list[dict], str]:
        """Runs YOLO detection if available; never fabricates detections when unavailable."""
        if self.backend != "ultralytics_yolo" or self.model is None or bgr_image is None:
            return [], self.backend

        results = self.model.predict(bgr_image, conf=conf_threshold, verbose=False)
        detections: list[dict] = []
        for r in results:
            names = r.names
            for box in r.boxes:
                cls_id = int(box.cls[0].item())
                label = str(names.get(cls_id, cls_id))
                if label not in RELEVANT_CLASSES:
                    continue
                conf = float(box.conf[0].item())
                xyxy = [round(float(v), 1) for v in box.xyxy[0].tolist()]
                detections.append(
                    {
                        "label": label,
                        "confidence": round(conf, 4),
                        "bbox_xyxy": xyxy,
                        "source": "ultralytics_yolo",
                    }
                )
        return detections, self.backend

    def status(self) -> dict:
        return {
            "model": "yolo_object_detector",
            "active_backend": self.backend,
            "weights_exist": self.model_path.exists(),
            "weights_path": str(self.model_path),
            "load_error": self.load_error,
            "monitored_classes": sorted(RELEVANT_CLASSES),
        }
