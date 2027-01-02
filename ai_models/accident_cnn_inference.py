"""Unified Accident vs Non-Accident CNN inference wrapper."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)
IMG_SIZE = 96


def _build_torch_accident_cnn():
    import torch.nn as nn

    class AccidentCNN(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv2d(3, 16, 3, padding=1),
                nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(16, 32, 3, padding=1),
                nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(32, 48, 3, padding=1),
                nn.ReLU(),
                nn.AdaptiveAvgPool2d((3, 3)),
                nn.Flatten(),
                nn.Dropout(0.3),
                nn.Linear(48 * 3 * 3, 32),
                nn.ReLU(),
                nn.Linear(32, 1),
            )

        def forward(self, x):
            return self.net(x)

    return AccidentCNN()


class AccidentCNNClassifier:
    def __init__(self, keras_path: str | Path, torch_path: str | Path) -> None:
        self.keras_path = Path(keras_path)
        self.torch_path = Path(torch_path)
        self.backend = "unavailable"
        self.model = None
        self._load()

    def _load(self) -> None:
        if self.keras_path.exists():
            try:
                from tensorflow import keras  # type: ignore

                self.model = keras.models.load_model(self.keras_path)
                self.backend = "tensorflow_keras"
                logger.info("Loaded Keras accident CNN from %s", self.keras_path)
                return
            except Exception as exc:
                logger.warning("Could not load Keras accident CNN: %s", exc)

        if self.torch_path.exists():
            try:
                import torch

                model = _build_torch_accident_cnn()
                model.load_state_dict(torch.load(self.torch_path, map_location="cpu", weights_only=True))
                model.eval()
                self.model = model
                self.backend = "pytorch_cnn_bootstrap"
                logger.info("Loaded PyTorch accident CNN from %s", self.torch_path)
                return
            except Exception as exc:
                logger.warning("Could not load PyTorch accident CNN: %s", exc)

        self.backend = "cv_edge_heuristic_fallback"

    def predict_bgr_image(self, bgr_image: np.ndarray) -> Tuple[str, float, str]:
        """Returns (label: 'accident'|'normal', accident_probability, backend_name)."""
        if bgr_image is None or bgr_image.size == 0:
            return "normal", 0.0, self.backend

        rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (IMG_SIZE, IMG_SIZE)).astype(np.float32) / 255.0

        if self.backend == "tensorflow_keras" and self.model is not None:
            prob = float(self.model.predict(resized[None, ...], verbose=0).reshape(-1)[0])
            return ("accident" if prob >= 0.5 else "normal"), round(prob, 4), self.backend

        if self.backend == "pytorch_cnn_bootstrap" and self.model is not None:
            import torch

            inp = torch.from_numpy(resized).permute(2, 0, 1).unsqueeze(0)
            with torch.no_grad():
                prob = float(torch.sigmoid(self.model(inp)).item())
            return ("accident" if prob >= 0.5 else "normal"), round(prob, 4), self.backend

        # Honest low-confidence fallback heuristic (high edge density + warm flare pixels)
        gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 80, 160)
        edge_ratio = float(np.mean(edges > 0))
        score = min(0.65, max(0.05, edge_ratio * 2.5))
        return ("accident" if score >= 0.5 else "normal"), round(score, 4), "cv_edge_heuristic_fallback"

    def status(self) -> dict:
        return {
            "model": "accident_cnn",
            "active_backend": self.backend,
            "keras_artifact_exists": self.keras_path.exists(),
            "torch_artifact_exists": self.torch_path.exists(),
            "keras_path": str(self.keras_path),
            "torch_path": str(self.torch_path),
        }
