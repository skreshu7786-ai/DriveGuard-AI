"""
Accident vs Non-Accident CNN Training Script
============================================
Primary mode: TensorFlow/Keras CNN (MobileNetV2 transfer learning or custom CNN)
on real dashcam/CCTV accident datasets (e.g., Car Crash Dataset CCD or CADP):
    <dataset_dir>/train/normal/*.jpg
    <dataset_dir>/train/accident/*.jpg
    <dataset_dir>/val/normal/*.jpg
    <dataset_dir>/val/accident/*.jpg
    <dataset_dir>/test/normal/*.jpg
    <dataset_dir>/test/accident/*.jpg

Bootstrap mode (--synthetic-pytorch): Trains a lightweight PyTorch CNN on
synthetic collision-scene proxy images ONLY to verify end-to-end inference and
evaluation metrics computation. Results are explicitly marked synthetic.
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
IMG_SIZE = 96


def _generate_synthetic_scene(is_accident: bool, rng: np.random.Generator) -> np.ndarray:
    """Generates a 96x96 RGB proxy road scene (NOT real crash imagery)."""
    img = np.zeros((IMG_SIZE, IMG_SIZE, 3), dtype=np.uint8)
    # Sky + asphalt road
    img[:36, :] = rng.integers(110, 175, size=(1, 1, 3), dtype=np.uint8)
    img[36:, :] = rng.integers(45, 78, size=(1, 1, 3), dtype=np.uint8)
    noise = rng.normal(0, 6.0, img.shape)
    img = np.clip(img + noise, 0, 255).astype(np.uint8)
    # Road lane divider
    for y in range(42, IMG_SIZE, 14):
        cv2.line(img, (48, y), (48, y + 7), (220, 220, 190), 2)

    if not is_accident:
        # Clean parallel vehicles
        cv2.rectangle(img, (18, 52), (40, 74), (60, 140, 200), -1)
        cv2.rectangle(img, (56, 48), (78, 70), (190, 190, 195), -1)
    else:
        # Overlapping rotated vehicle silhouettes + flare/debris cue
        pts1 = np.array([[26, 48], [52, 42], [58, 66], [30, 72]], np.int32)
        pts2 = np.array([[44, 52], [72, 60], [66, 80], [38, 72]], np.int32)
        cv2.fillConvexPoly(img, pts1, (40, 80, 180))
        cv2.fillConvexPoly(img, pts2, (200, 60, 45))
        # High-contrast debris streaks & smoke patch
        for _ in range(int(rng.integers(5, 11))):
            x1, y1 = int(rng.integers(25, 75)), int(rng.integers(40, 85))
            x2, y2 = x1 + int(rng.integers(-12, 13)), y1 + int(rng.integers(-10, 11))
            cv2.line(img, (x1, y1), (x2, y2), (240, 120, 40), 1)
        cv2.circle(img, (48 + int(rng.integers(-6, 7)), 54), int(rng.integers(8, 13)), (175, 175, 175), -1)

    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def build_synthetic_dataset(n_per_class: int = 220, seed: int = 99) -> Tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    images, labels = [], []
    for label in (0, 1):
        for _ in range(n_per_class):
            images.append(_generate_synthetic_scene(is_accident=(label == 1), rng=rng))
            labels.append(label)
    X = np.array(images, dtype=np.float32) / 255.0
    y = np.array(labels, dtype=np.int64)
    idx = rng.permutation(len(X))
    return X[idx], y[idx]


def train_keras_accident_cnn(dataset_dir: Path, epochs: int = 15, batch_size: int = 32) -> dict:
    try:
        from tensorflow import keras
        from tensorflow.keras import layers
    except ImportError as exc:
        raise RuntimeError(
            "TensorFlow/Keras is not installed. Install ai_models/requirements-ai-full.txt "
            "in an isolated venv, or pass --synthetic-pytorch."
        ) from exc

    train_ds = keras.utils.image_dataset_from_directory(
        dataset_dir / "train",
        image_size=(IMG_SIZE, IMG_SIZE),
        batch_size=batch_size,
        label_mode="binary",
        class_names=["normal", "accident"],
    )
    val_ds = keras.utils.image_dataset_from_directory(
        dataset_dir / "val",
        image_size=(IMG_SIZE, IMG_SIZE),
        batch_size=batch_size,
        label_mode="binary",
        class_names=["normal", "accident"],
        shuffle=False,
    )
    test_ds = keras.utils.image_dataset_from_directory(
        dataset_dir / "test",
        image_size=(IMG_SIZE, IMG_SIZE),
        batch_size=batch_size,
        label_mode="binary",
        class_names=["normal", "accident"],
        shuffle=False,
    )

    model = keras.Sequential(
        [
            layers.Input(shape=(IMG_SIZE, IMG_SIZE, 3)),
            layers.Rescaling(1.0 / 255.0),
            layers.RandomFlip("horizontal"),
            layers.RandomZoom(0.1),
            layers.Conv2D(32, (3, 3), activation="relu", padding="same"),
            layers.MaxPooling2D(2),
            layers.Conv2D(64, (3, 3), activation="relu", padding="same"),
            layers.MaxPooling2D(2),
            layers.Conv2D(128, (3, 3), activation="relu", padding="same"),
            layers.GlobalAveragePooling2D(),
            layers.Dropout(0.4),
            layers.Dense(64, activation="relu"),
            layers.Dense(1, activation="sigmoid"),
        ]
    )
    model.compile(optimizer="adam", loss="binary_crossentropy", metrics=["accuracy"])
    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=epochs,
        callbacks=[keras.callbacks.EarlyStopping(patience=4, restore_best_weights=True)],
    )

    y_true, y_prob = [], []
    start = time.perf_counter()
    for bx, by in test_ds:
        y_prob.extend(model.predict(bx, verbose=0).reshape(-1).tolist())
        y_true.extend(by.numpy().reshape(-1).astype(int).tolist())
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    y_pred = [1 if p >= 0.5 else 0 for p in y_prob]

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = ARTIFACTS_DIR / "accident_cnn.keras"
    model.save(out_path)

    report = {
        "model_name": "accident_cnn",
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
            y_true, y_pred, target_names=["normal", "accident"], zero_division=0, output_dict=True
        ),
    }
    (ARTIFACTS_DIR / "accident_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def train_synthetic_pytorch_accident_cnn(epochs: int = 8) -> dict:
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset

    torch.manual_seed(99)
    X_train, y_train = build_synthetic_dataset(n_per_class=180, seed=99)
    X_test, y_test = build_synthetic_dataset(n_per_class=60, seed=2026)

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

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            return self.net(x)

    train_loader = DataLoader(
        TensorDataset(
            torch.from_numpy(X_train).permute(0, 3, 1, 2),
            torch.from_numpy(y_train).float().unsqueeze(1),
        ),
        batch_size=32,
        shuffle=True,
    )
    model = AccidentCNN()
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
    tx = torch.from_numpy(X_test).permute(0, 3, 1, 2)
    start = time.perf_counter()
    with torch.no_grad():
        probs = torch.sigmoid(model(tx).squeeze(1)).numpy()
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    y_pred = (probs >= 0.5).astype(int)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = ARTIFACTS_DIR / "accident_cnn.pt"
    torch.save(model.state_dict(), out_path)

    report = {
        "model_name": "accident_cnn",
        "framework": "pytorch_cnn_bootstrap",
        "artifact_path": str(out_path),
        "data_source": "synthetic_road_scenes_demo_only",
        "is_synthetic_only": True,
        "test_samples": int(len(y_test)),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "avg_inference_ms": round(elapsed_ms / max(len(y_test), 1), 4),
        "classification_report": classification_report(
            y_test, y_pred, target_names=["normal", "accident"], zero_division=0, output_dict=True
        ),
        "note": (
            "SYNTHETIC DEMO ONLY: Trained on procedurally drawn proxy road scenes to verify "
            "CNN inference wiring. NOT real-world crash detection accuracy. Retrain on real "
            "CCD / CADP dashcam datasets before deployment."
        ),
    }
    (ARTIFACTS_DIR / "accident_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Train DriveGuard Accident CNN")
    parser.add_argument("--dataset-dir", type=Path, default=None)
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--synthetic-pytorch", action="store_true")
    args = parser.parse_args()

    if args.synthetic_pytorch:
        res = train_synthetic_pytorch_accident_cnn(epochs=min(args.epochs, 12))
    elif args.dataset_dir:
        res = train_keras_accident_cnn(args.dataset_dir, epochs=args.epochs, batch_size=args.batch_size)
    else:
        raise SystemExit("Specify --dataset-dir <path> (Keras) or --synthetic-pytorch (pipeline demo).")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
