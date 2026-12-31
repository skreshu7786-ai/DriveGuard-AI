# AI Model & Routing Limitations

1. **Driver Monitoring (EAR & Eye-State):**
   - When `face_landmarker.task` is absent, OpenCV Haar cascade approximates eye openness using dark-pixel vertical spread, which degrades under sunglasses, dark cabins, strong glare, extreme head tilt, or partial occlusion.
   - Bootstrap eye-state CNN weights (`eye_state_cnn.pt`) were trained on synthetic geometric eye images strictly for pipeline verification — NOT real-world accuracy.
2. **YOLO Distraction Detection:**
   - Disabled cleanly (`active_backend: "unavailable"`) when `ultralytics` and `yolov8n.pt` are not installed. The system never fabricates fake detections.
3. **Accident CNN Classification:**
   - Bootstrap `accident_cnn.pt` was trained on synthetic proxy scenes only. Real-world dashcam deployment requires retraining on CCD/CADP with multi-clip validation.
   - Single abnormal IMU spikes are filtered by the time-window evaluator to curb pothole/phone-drop false alarms, though severe bumps combined with visual clutter can still require human verification.
4. **Preliminary Severity Triage:**
   - Rule-based heuristic triage is **NOT a medical diagnosis**. Responders must clinically assess injuries.
5. **Routing:**
   - Local NetworkX Dijkstra computes theoretical shortest paths using static edge weights and assumed road speeds. Even with OSRM enabled, live traffic congestion, accidents, and closures are not modeled.
6. **Notifications:**
   - Email and SMS are reported as `unconfigured` unless real SMTP/SMS gateway credentials are configured, and are never falsely reported as delivered.
