# Dataset Preparation Guide

> DriveGuard AI-IoT ships **only** synthetic bootstrap weights in `ai_models/artifacts/` to verify end-to-end inference pipelines. Before any real-world deployment or academic benchmark claim, download and prepare real public datasets below and retrain using `ai_models/train_eye_cnn.py` and `ai_models/train_accident_cnn.py`.

## 1. Eye-State Classification (Driver Drowsiness)
Recommended public datasets (respect each dataset's license terms):
- **MRL Eye Dataset** (infrared + visible eye crops, open/closed labels)
- **CEW (Closed Eyes in the Wild)**
- **NTHU-DDD** (drowsiness video benchmark — extract eye ROI frames)

Expected directory structure:
```text
datasets/mrl_eye/
├── train/
│   ├── open/
│   └── closed/
├── val/
│   ├── open/
│   └── closed/
└── test/
    ├── open/
    └── closed/
```
Split rule: Split **by subject/driver ID** (e.g., 70% train / 15% val / 15% test) to prevent subject leakage.

## 2. Accident vs Non-Accident Vision Classification
Recommended public datasets:
- **Car Crash Dataset (CCD)** — dashcam collision clips & non-accident frames
- **CADP (Car Accident Detection and Prediction)** — CCTV traffic scenes
- **DoTA (Detection of Traffic Anomaly)**

Expected directory structure:
```text
datasets/ccd/
├── train/
│   ├── normal/
│   └── accident/
├── val/
│   ├── normal/
│   └── accident/
└── test/
    ├── normal/
    └── accident/
```
Split rule: Split **by video clip/incident** so consecutive frames from the same crash never appear in both train and test.

## 3. YOLO Distraction / Object Detection
Use pretrained COCO weights (`yolov8n.pt` via `ultralytics`) which already include `cell phone`, `person`, `car`, `truck`, `bus`, `motorcycle`, `bicycle`, `cup`, and `bottle`. Optionally fine-tune on **State Farm Distracted Driver Detection** for steering/texting classes.
Place weights at `ai_models/artifacts/yolov8n.pt`.
