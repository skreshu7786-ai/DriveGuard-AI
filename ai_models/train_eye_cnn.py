"""
Eye-State CNN Training Script (Open vs Closed Eyes)
===================================================
Primary mode: TensorFlow/Keras CNN trained on a real directory dataset
(e.g., MRL Eye Dataset or CEW) structured as:
    <dataset_dir>/train/open/*.png
    <dataset_dir>/train/closed/*.png
    <dataset_dir>/val/open/*.png
    <dataset_dir>/val/closed/*.png
    <dataset_dir>/test/open/*.png
    <dataset_dir>/test/closed/*.png

Bootstrap mode (--synthetic-pytorch): Trains a lightweight PyTorch CNN on
procedurally generated geometric eye images strictly to verify the end-to-end
neural-network inference pipeline when real datasets / TensorFlow are not yet
configured. Metrics from synthetic mode are EXPLICITLY labeled synthetic and
must NEVER be cited as real-world benchmark accuracy.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, f1_score, precision_score, recall_score

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
IMG_SIZE = 48


def _generate_synthetic_eye_image(is_open: bool, rng: np.random.Generator) -> np.ndarray:
    """Generates a 48x48 grayscale geometric eye proxy image for pipeline testing only."""
    img = np.full((IMG_SIZE, IMG_SIZE), rng.integers(145, 205), dtype=np.uint8)
    # Subtle skin texture noise
    noise = rng.normal(0, rng.uniform(4.0, 10.0), (IMG_SIZE, IMG_SIZE))
    img = np.clip(img + noise, 0, 255).astype(np.uint8)

    cx = IMG_SIZE // 2 + int(rng.integers(-3, 4))
    cy = IMG_SIZE // 2 + int(rng.integers(-3, 4))
    rx = int(rng.integers(13, 18))

    # Eyebrow arc
    brow_y = cy - int(rng.integers(9, 13))
    cv2.ellipse(img, (cx, brow_y), (rx + 2, 3), 0, 190, 350, int(rng.integers(35, 75)), 2)

    if is_open:
        ry = int(rng.integers(6, 10))
        cv2.ellipse(img, (cx, cy), (rx, ry), 0, 0, 360, int(rng.integers(225, 250)), -1)
        cv2.ellipse(img, (cx, cy), (rx, ry), 0, 0, 360, int(rng.integers(30, 65)), 2)
        iris_r = max(4, int(ry * 0.85))
        ix = cx + int(rng.integers(-2, 3))
        cv2.circle(img, (ix, cy), iris_r, int(rng.integers(25, 60)), -1)
        cv2.circle(img, (ix - 1, cy - 1), max(1, iris_r // 3), 240, -1)
    else:
        thickness = int(rng.integers(2, 4))
        bend = int(rng.integers(-2, 4))
        pts = np.array(
            [
                [cx - rx, cy],
                [cx - rx // 2, cy + bend],
                [cx, cy + bend + 1],
                [cx + rx // 2, cy + bend],
                [cx + rx, cy],
            ],
            dtype=np.int32,
        )
        cv2.polylines(img, [pts], False, int(rng.integers(25, 65)), thickness)

    if rng.random() < 0.5:
        img = cv2.GaussianBlur(img, (3, 3), 0)
    return img


def build_synthetic_dataset(n_per_class: int = 400, seed: int = 42) -> Tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    images, labels = [], []
    # 0 = closed, 1 = open
    for label in (0, 1):
        for _ in range(n_per_class):
            images.append(_generate_synthetic_eye_image(is_open=(label == 1), rng=rng))
            labels.append(label)
    X = np.array(images, dtype=np.float32) / 255.0
    y = np.array(labels, dtype=np.int64)
    idx = rng.permutation(len(X))
    return X[idx], y[idx]


def train_keras_eye_cnn(dataset_dir: Path, epochs: int = 20, batch_size: int = 32) -> dict:
    """Trains a TensorFlow/Keras CNN on a real directory-structured eye dataset."""
    try:
        import tensorflow as tf
        from tensorflow import keras
        from tensorflow.keras import layers
    except ImportError as exc:
        raise RuntimeError(
            "TensorFlow/Keras is not installed in this Python environment. "
            "Install ai_models/requirements-ai-full.txt in an isolated venv, or pass --synthetic-pytorch."
        ) from exc

    train_ds = keras.utils.image_dataset_from_directory(
        dataset_dir / "train",
        image_size=(IMG_SIZE, IMG_SIZE),
        color_mode="grayscale",
        batch_size=batch_size,
        label_mode="binary",
        class_names=["closed", "open"],
    )
    val_ds = keras.utils.image_dataset_from_directory(
        dataset_dir / "val",
        image_size=(IMG_SIZE, IMG_SIZE),
        color_mode="grayscale",
        batch_size=batch_size,
        label_mode="binary",
        class_names=["closed", "open"],
        shuffle=False,
    )
    test_ds = keras.utils.image_dataset_from_directory(
        dataset_dir / "test",
        image_size=(IMG_SIZE, IMG_SIZE),
        color_mode="grayscale",
        batch_size=batch_size,
        label_mode="binary",
        class_names=["closed", "open"],
        shuffle=False,
    )

    model = keras.Sequential(
        [
            layers.Input(shape=(IMG_SIZE, IMG_SIZE, 1)),
            layers.Rescaling(1.0 / 255.0),
            layers.RandomFlip("horizontal"),
            layers.RandomRotation(0.08),
            layers.RandomContrast(0.15),
            layers.Conv2D(32, (3, 3), activation="relu", padding="same"),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Conv2D(64, (3, 3), activation="relu", padding="same"),
            layers.BatchNormalization(),
            layers.MaxPooling2D((2, 2)),
            layers.Conv2D(128, (3, 3), activation="relu", padding="same"),
            layers.MaxPooling2D((2, 2)),
            layers.Flatten(),
            layers.Dropout(0.35),
            layers.Dense(64, activation="relu"),
            layers.Dense(1, activation="sigmoid"),
        ]
    )
    model.compile(optimizer="adam", loss="binary_crossentropy", metrics=["accuracy"])

    callbacks = [
        keras.callbacks.EarlyStopping(monitor="val_loss", patience=4, restore_best_weights=True),
    ]
    model.fit(train_ds, validation_data=val_ds, epochs=epochs, callbacks=callbacks)

    y_true, y_prob = [], []
    start = time.perf_counter()
    for batch_x, batch_y in test_ds:
        probs = model.predict(batch_x, verbose=0).reshape(-1)
        y_prob.extend(probs.tolist())
        y_true.extend(batch_y.numpy().reshape(-1).astype(int).tolist())
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    y_pred = [1 if p >= 0.5 else 0 for p in y_prob]

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = ARTIFACTS_DIR / "eye_state_cnn.keras"
    model.save(out_path)

    report = {
        "model_name": "eye_state_cnn",
        "framework": "tensorflow_keras",
        "artifact_path": str(out_path),
        "data_source": f"real_directory_dataset:{dataset_dir.name}",
        "is_synthetic_only": False,
        "test_samples": len(y_true),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "avg_inference_ms": round(elapsed_ms / max(len(y_true), 1), 3),
        "classification_report": classification_report(
            y_true, y_pred, target_names=["closed", "open"], zero_division=0, output_dict=True
        ),
        "note": "Evaluated on user-supplied dataset test split.",
    }
    (ARTIFACTS_DIR / "eye_state_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def train_synthetic_pytorch_eye_cnn(epochs: int = 8) -> dict:
    """Trains a real PyTorch CNN on synthetic geometric eye images for pipeline verification only."""
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset

    torch.manual_seed(42)
    X_train, y_train = build_synthetic_dataset(n_per_class=260, seed=42)
    X_test, y_test = build_synthetic_dataset(n_per_class=80, seed=1337)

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

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.net(x)

    train_loader = DataLoader(
        TensorDataset(
            torch.from_numpy(X_train).unsqueeze(1),
            torch.from_numpy(y_train).float().unsqueeze(1),
        ),
        batch_size=32,
        shuffle=True,
    )

    model = EyeStateCNN()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    criterion = nn.BCEWithLogitsLoss()

    model.train()
    for _ in range(epochs):
        for bx, by in train_loader:
            optimizer.zero_grad()
            loss = criterion(model(bx), by)
            loss.backward()
            optimizer.step()

    model.eval()
    tx = torch.from_numpy(X_test).unsqueeze(1)
    start = time.perf_counter()
    with torch.no_grad():
        logits = model(tx).squeeze(1)
        probs = torch.sigmoid(logits).numpy()
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    y_pred = (probs >= 0.5).astype(int)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = ARTIFACTS_DIR / "eye_state_cnn.pt"
    torch.save(model.state_dict(), out_path)

    report = {
        "model_name": "eye_state_cnn",
        "framework": "pytorch_cnn_bootstrap",
        "artifact_path": str(out_path),
        "data_source": "synthetic_geometric_eyes_demo_only",
        "is_synthetic_only": True,
        "test_samples": int(len(y_test)),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "avg_inference_ms": round(elapsed_ms / max(len(y_test), 1), 4),
        "classification_report": classification_report(
            y_test, y_pred, target_names=["closed", "open"], zero_division=0, output_dict=True
        ),
        "note": (
            "SYNTHETIC DEMO ONLY: Trained and evaluated on procedurally generated geometric "
            "eye images to verify live CNN inference. NOT real-world accuracy. Retrain with "
            "TensorFlow/Keras on MRL Eye or CEW datasets before production deployment."
        ),
    }
    (ARTIFACTS_DIR / "eye_state_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train DriveGuard Eye-State CNN")
    parser.add_argument("--dataset-dir", type=Path, default=None, help="Path to train/val/test eye dataset")
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--synthetic-pytorch", action="store_true")
    args = parser.parse_args()

    if args.synthetic_pytorch:
        res = train_synthetic_pytorch_eye_cnn(epochs=min(args.epochs, 12))
    elif args.dataset_dir:
        res = train_keras_eye_cnn(args.dataset_dir, epochs=args.epochs, batch_size=args.batch_size)
    else:
        raise SystemExit("Specify --dataset-dir <path> (Keras) or --synthetic-pytorch (pipeline demo).")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
