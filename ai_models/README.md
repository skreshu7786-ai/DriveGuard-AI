# AI Models Module — DriveGuard AI-IoT

This directory contains training scripts, inference wrappers, and evaluation tooling for:

1. **Eye-State CNN (`train_eye_cnn.py`, `eye_state_inference.py`)**
   - Binary classification (`closed` vs `open`) on 48x48 grayscale eye crops.
   - Primary path: TensorFlow/Keras CNN trained on real datasets (MRL Eye / CEW).
   - Fallback bootstrap: PyTorch CNN trained on synthetic geometric eyes strictly to verify end-to-end inference execution.

2. **Accident Detection CNN (`train_accident_cnn.py`, `accident_cnn_inference.py`)**
   - Binary classification (`normal` vs `accident`) on 96x96 RGB frames.
   - Primary path: TensorFlow/Keras CNN trained on real datasets (CCD / CADP).
   - Fallback bootstrap: PyTorch CNN trained on synthetic proxy road scenes strictly to verify wiring.

3. **Object Detection (`yolo_detector.py`)**
   - Wraps `ultralytics.YOLO` (e.g. `yolov8n.pt`) to detect `cell phone`, `person`, `car`, `truck`, `bus`, `motorcycle`, `bicycle`.
   - When `ultralytics` or weights are absent, it explicitly reports `active_backend: "unavailable"` and does NOT fabricate detections.

## Running Full TensorFlow/Keras & YOLO Training (Isolated Venv)
```bash
python -m venv .venv-ai
.venv-ai\Scripts\activate
pip install -r ai_models/requirements-ai-full.txt

python ai_models/train_eye_cnn.py --dataset-dir datasets/mrl_eye --epochs 20
python ai_models/train_accident_cnn.py --dataset-dir datasets/ccd --epochs 20
python ai_models/evaluate_models.py
```

## Honesty Guarantee
Every JSON report in `ai_models/artifacts/` carries `"is_synthetic_only"` and `"data_source"`. Synthetic demo metrics must never be cited as real-world deployment accuracy.
