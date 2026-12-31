"""Unified Eye-State CNN inference wrapper (Keras -> PyTorch -> Honest Fallback)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np

logger = logging.getLogger(__name__)
IMG_SIZE = 48


def _build_torch_eye_cnn():
    import torch.nn as nn

    class EyeStateCNN(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = nn.Sequential(
                nn.Conv2d(1, 16, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(16, 32, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.MaxPool2d(2),
                nn.Conv2d(32, 48, kernel_size=3, padding=1),
                nn.ReLU(),
                nn.AdaptiveAvgPool2d((3, 3)),
                nn.Flatten(),
                nn.Dropout(0.25),
                nn.Linear(48 * 3 * 3, 32),
                nn.ReLU(),
                nn.Linear(32, 1),
            )

        def forward(self, x):
            return self.net(x)

    return EyeStateCNN()


class EyeStateClassifier:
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
                logger.info("Loaded Keras eye-state CNN from %s", self.keras_path)
                return
            except Exception as exc:
                logger.warning("Could not load Keras eye-state CNN: %s", exc)

        if self.torch_path.exists():
            try:
                import torch

                model = _build_torch_eye_cnn()
                model.load_state_dict(torch.load(self.torch_path, map_location="cpu", weights_only=True))
                model.eval()
                self.model = model
                self.backend = "pytorch_cnn_bootstrap"
                logger.info("Loaded PyTorch eye-state CNN from %s", self.torch_path)
                return
            except Exception as exc:
                logger.warning("Could not load PyTorch eye-state CNN: %s", exc)

        self.backend = "ear_heuristic_fallback"

    def predict_eye_crop(self, gray_crop: np.ndarray) -> Tuple[str, float, str]:
        """Returns (label: 'open'|'closed'|'unknown', confidence, backend_name)."""
        if gray_crop is None or gray_crop.size == 0:
            return "unknown", 0.0, self.backend

        resized = cv2.resize(gray_crop, (IMG_SIZE, IMG_SIZE)).astype(np.float32) / 255.0

        if self.backend == "tensorflow_keras" and self.model is not None:
            inp = resized[None, ..., None]
            prob_open = float(self.model.predict(inp, verbose=0).reshape(-1)[0])
            if prob_open >= 0.5:
                return "open", round(prob_open, 4), self.backend
            return "closed", round(1.0 - prob_open, 4), self.backend

        if self.backend == "pytorch_cnn_bootstrap" and self.model is not None:
            import torch

            inp = torch.from_numpy(resized).unsqueeze(0).unsqueeze(0)
            with torch.no_grad():
                prob_open = float(torch.sigmoid(self.model(inp)).item())
            if prob_open >= 0.5:
                return "open", round(prob_open, 4), self.backend
            return "closed", round(1.0 - prob_open, 4), self.backend

        # Honest fallback using local contrast/dark-pupil ratio
        std = float(np.std(resized))
        label = "open" if std >= 0.14 else "closed"
        conf = min(0.75, max(0.35, abs(std - 0.14) * 4.0 + 0.4))
        return label, round(conf, 4), "ear_heuristic_fallback"

    def status(self) -> dict:
        return {
            "model": "eye_state_cnn",
            "active_backend": self.backend,
            "keras_artifact_exists": self.keras_path.exists(),
            "torch_artifact_exists": self.torch_path.exists(),
            "keras_path": str(self.keras_path),
            "torch_path": str(self.torch_path),
        }
