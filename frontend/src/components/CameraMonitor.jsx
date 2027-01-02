import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  CameraOff,
  Compass,
  Eye,
  Play,
  ScanFace,
  ShieldAlert,
  Smartphone,
  Square,
  Wind,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { playAudioAlarm } from "../utils/audioAlarm";

function drawClosedContour(ctx, pts, w, h, stroke, fill) {
  if (!Array.isArray(pts) || pts.length < 3) return;
  ctx.beginPath();
  ctx.moveTo(pts[0][0] * w, pts[0][1] * h);
  for (let i = 1; i < pts.length; i += 1) {
    ctx.lineTo(pts[i][0] * w, pts[i][1] * h);
  }
  ctx.closePath();
  if (fill) {
    ctx.fillStyle = fill;
    ctx.fill();
  }
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 1.8;
  ctx.stroke();

  ctx.fillStyle = stroke;
  for (const [px, py] of pts) {
    ctx.beginPath();
    ctx.arc(px * w, py * h, 2.2, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawCornerBrackets(ctx, x, y, bw, bh, color) {
  const len = Math.max(12, Math.min(bw, bh) * 0.22);
  ctx.strokeStyle = color;
  ctx.lineWidth = 2.6;
  ctx.beginPath();
  // Top-left
  ctx.moveTo(x, y + len);
  ctx.lineTo(x, y);
  ctx.lineTo(x + len, y);
  // Top-right
  ctx.moveTo(x + bw - len, y);
  ctx.lineTo(x + bw, y);
  ctx.lineTo(x + bw, y + len);
  // Bottom-left
  ctx.moveTo(x, y + bh - len);
  ctx.lineTo(x, y + bh);
  ctx.lineTo(x + len, y + bh);
  // Bottom-right
  ctx.moveTo(x + bw - len, y + bh);
  ctx.lineTo(x + bw, y + bh);
  ctx.lineTo(x + bw, y + bh - len);
  ctx.stroke();
}

export function deriveHudState({ camActive, camError, pipelineOnline, result }) {
  if (camError) {
    return { code: "CAMERA OFFLINE", tone: "critical", detail: "Camera access unavailable or denied" };
  }
  if (!result) {
    if (!pipelineOnline) {
      return { code: "AI PIPELINE OFFLINE", tone: "critical", detail: "FaceLandmarker model unavailable" };
    }
    if (!camActive) {
      return { code: "CAMERA OFFLINE", tone: "muted", detail: "Start webcam or run labeled simulation" };
    }
    return { code: "AWAITING FRAME", tone: "cyan", detail: "Click Analyze Frame or enable Auto Loop" };
  }
  if (result.ai_pipeline_status === "offline" || result.drowsiness_status === "ai_pipeline_offline") {
    return { code: "AI PIPELINE OFFLINE", tone: "critical", detail: "Real facial landmark inference unavailable" };
  }
  if (!result.is_simulated && !camActive) {
    return { code: "CAMERA OFFLINE", tone: "muted", detail: "Last reading preserved • camera stopped" };
  }
  if (!result.face_detected) {
    return { code: "NO FACE", tone: "warning", detail: "No valid facial landmarks detected" };
  }
  if (result.drowsiness_status === "critical_drowsiness" || result.fatigue_status === "critical_fatigue") {
    return {
      code: "CRITICAL FATIGUE",
      tone: "critical",
      detail: result.warning_message || "Prolonged eye closure detected",
    };
  }
  if (result.phone_detected || result.distraction_status === "distracted_phone") {
    return {
      code: "PHONE DISTRACTION",
      tone: "critical",
      detail: result.warning_message || "Mobile device detected near driver",
    };
  }
  if (result.drowsiness_status === "drowsy" || result.fatigue_status === "fatigued") {
    return {
      code: "DROWSY",
      tone: "warning",
      detail: result.warning_message || "Low EAR / fatigue indicator active",
    };
  }
  if (result.distraction_status === "distracted_head_pose" || result.fatigue_status === "mild_fatigue") {
    return {
      code: result.distraction_status === "distracted_head_pose" ? "HEAD TURNED" : "MILD FATIGUE",
      tone: "warning",
      detail: result.warning_message || "Attention deviation detected",
    };
  }
  if (result.ear_avg != null) {
    return {
      code: "NORMAL / ATTENTIVE",
      tone: "teal",
      detail: result.is_simulated
        ? "Simulated valid detection (is_simulated=true)"
        : "Live MediaPipe landmark verification active",
    };
  }
  return { code: "AI PIPELINE OFFLINE", tone: "critical", detail: "Metrics unavailable" };
}

export default function CameraMonitor({
  vehicleId,
  driverId,
  modelStatus,
  audioEnabled = true,
  audioVolume = 0.7,
  onAnalysis,
  onAlarmTriggered,
  onStateChange,
}) {
  const { notify } = useToast();
  const videoRef = useRef(null);
  const captureCanvasRef = useRef(null);
  const overlayCanvasRef = useRef(null);
  const streamRef = useRef(null);
  const timerRef = useRef(null);

  const [camActive, setCamActive] = useState(false);
  const [autoRunning, setAutoRunning] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [camError, setCamError] = useState("");

  const pipelineOnline = modelStatus ? Boolean(modelStatus.ai_pipeline_online) : true;
  const hudState = deriveHudState({ camActive, camError, pipelineOnline, result: lastResult });
  const onStateChangeRef = useRef(onStateChange);
  onStateChangeRef.current = onStateChange;

  useEffect(() => {
    onStateChangeRef.current?.({ camActive, camError, pipelineOnline, hudState, lastResult });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [camActive, camError, pipelineOnline, hudState.code, hudState.tone, lastResult]);

  const stopCamera = useCallback(() => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setAutoRunning(false);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    setCamActive(false);
  }, []);

  useEffect(() => () => stopCamera(), [stopCamera]);

  // Draw real landmarks onto HUD overlay canvas — never draw fake boxes
  useEffect(() => {
    const canvas = overlayCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    if (!lastResult || !lastResult.face_detected || !lastResult.landmarks_json) return;

    const lm = lastResult.landmarks_json;
    const isCritical =
      lastResult.drowsiness_status === "critical_drowsiness" ||
      lastResult.phone_detected ||
      lastResult.fatigue_status === "critical_fatigue";
    const isWarn =
      lastResult.drowsiness_status === "drowsy" ||
      lastResult.distraction_status !== "attentive" ||
      lastResult.fatigue_status === "fatigued" ||
      lastResult.fatigue_status === "mild_fatigue";
    const mainColor = isCritical ? "#FF4057" : isWarn ? "#FFB020" : "#00D9F5";
    const eyeColor = isCritical ? "#FF4057" : isWarn ? "#FFB020" : "#00D6A0";

    if (Array.isArray(lm.face_box) && lm.face_box.length === 4) {
      const [bx, by, bw, bh] = lm.face_box;
      ctx.strokeStyle = `${mainColor}44`;
      ctx.lineWidth = 1;
      ctx.strokeRect(bx * w, by * h, bw * w, bh * h);
      drawCornerBrackets(ctx, bx * w, by * h, bw * w, bh * h, mainColor);

      ctx.fillStyle = "#070B12CC";
      ctx.fillRect(bx * w, Math.max(0, by * h - 20), 148, 18);
      ctx.font = "600 10px 'JetBrains Mono', monospace";
      ctx.fillStyle = mainColor;
      ctx.fillText(
        `EAR ${lastResult.ear_avg != null ? lastResult.ear_avg.toFixed(2) : "--"} • MAR ${
          lastResult.mar != null ? lastResult.mar.toFixed(2) : "--"
        }`,
        bx * w + 5,
        Math.max(12, by * h - 8)
      );
    }

    drawClosedContour(ctx, lm.left_eye, w, h, eyeColor, `${eyeColor}22`);
    drawClosedContour(ctx, lm.right_eye, w, h, eyeColor, `${eyeColor}22`);
    drawClosedContour(
      ctx,
      lm.mouth,
      w,
      h,
      lastResult.mar != null && lastResult.mar >= 0.6 ? "#FFB020" : "#00D9F5",
      "#00D9F518"
    );

    if (Array.isArray(lm.nose) && Array.isArray(lm.pose_tip)) {
      const [nx, ny] = lm.nose;
      const [tx, ty] = lm.pose_tip;
      ctx.beginPath();
      ctx.moveTo(nx * w, ny * h);
      ctx.lineTo(tx * w, ty * h);
      ctx.strokeStyle = "#FFB020";
      ctx.lineWidth = 2.4;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(tx * w, ty * h, 3.2, 0, Math.PI * 2);
      ctx.fillStyle = "#FFB020";
      ctx.fill();
    }
  }, [lastResult]);

  const handleAudioCheck = useCallback(
    (resData) => {
      const isCritical =
        resData.drowsiness_status === "critical_drowsiness" ||
        resData.fatigue_status === "critical_fatigue" ||
        resData.phone_detected;
      const isWarning =
        resData.drowsiness_status === "drowsy" ||
        resData.fatigue_status === "fatigued" ||
        resData.distraction_status === "distracted_head_pose" ||
        Boolean(resData.warning_message);
      if (isCritical || isWarning) {
        const played = playAudioAlarm({
          level: isCritical ? "critical" : "warning",
          volume: audioVolume,
          muted: !audioEnabled,
          cooldownMs: 1800,
        });
        if (played) {
          onAlarmTriggered?.({
            level: isCritical ? "critical" : "warning",
            reason: resData.warning_message || hudState.code,
            at: new Date().toISOString(),
          });
        }
      }
    },
    [audioEnabled, audioVolume, onAlarmTriggered, hudState.code]
  );

  const startCamera = async () => {
    setCamError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setCamError("Browser camera API unavailable. Use localhost/HTTPS, or test with the clearly labeled simulation triggers below.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
      }
      setCamActive(true);
    } catch (err) {
      setCamError(`Webcam access failed: ${err.message}. Camera is marked CAMERA OFFLINE.`);
    }
  };

  const captureAndAnalyze = async () => {
    if (!videoRef.current || !captureCanvasRef.current || !camActive) return;
    const video = videoRef.current;
    if (video.readyState < 2) return;

    const canvas = captureCanvasRef.current;
    canvas.width = 480;
    canvas.height = 360;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const dataUrl = canvas.toDataURL("image/jpeg", 0.78);

    setAnalyzing(true);
    try {
      const res = await api.post("/api/monitoring/analyze-frame", {
        driver_id: driverId || null,
        vehicle_id: vehicleId || null,
        image_base64: dataUrl,
        simulated_mode: false,
      });
      setLastResult(res.data);
      handleAudioCheck(res.data);
      onAnalysis?.(res.data);
    } catch (err) {
      notify(getErrorMessage(err, "Frame analysis failed"), "error");
    } finally {
      setAnalyzing(false);
    }
  };

  const toggleAutoLoop = () => {
    if (autoRunning) {
      clearInterval(timerRef.current);
      timerRef.current = null;
      setAutoRunning(false);
      return;
    }
    captureAndAnalyze();
    timerRef.current = setInterval(captureAndAnalyze, 2000);
    setAutoRunning(true);
  };

  const runSimulatedFrame = async (opts, label) => {
    setAnalyzing(true);
    try {
      const res = await api.post("/api/monitoring/analyze-frame", {
        driver_id: driverId || null,
        vehicle_id: vehicleId || null,
        simulated_mode: true,
        ...opts,
      });
      setLastResult(res.data);
      handleAudioCheck(res.data);
      onAnalysis?.(res.data);
      if (res.data.warning_message) {
        notify(`[SIM] ${res.data.warning_message}`, "warning");
      } else {
        notify(`[SIM] ${label} recorded`, "info");
      }
    } catch (err) {
      notify(getErrorMessage(err, "Simulation failed"), "error");
    } finally {
      setAnalyzing(false);
    }
  };

  const toneStyle = {
    critical: "bg-[#FF4057]/15 border-[#FF4057]/60 text-[#FF4057]",
    warning: "bg-[#FFB020]/15 border-[#FFB020]/60 text-[#FFB020]",
    teal: "bg-[#00D6A0]/15 border-[#00D6A0]/60 text-[#00D6A0]",
    cyan: "bg-[#00D9F5]/15 border-[#00D9F5]/60 text-[#00D9F5]",
    muted: "bg-[#131F31]/90 border-[#1D2B3D] text-[#91A1B7]",
  }[hudState.tone];

  return (
    <div className="space-y-4">
      {/* Live Camera HUD Viewport */}
      <div className="relative bg-[#070B12] rounded-xl border border-[#1D2B3D] overflow-hidden aspect-video flex items-center justify-center">
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted
          className={`w-full h-full object-cover ${camActive ? "block" : "hidden"}`}
        />
        <canvas ref={captureCanvasRef} className="hidden" />
        <canvas
          ref={overlayCanvasRef}
          width={640}
          height={360}
          className={`absolute inset-0 w-full h-full pointer-events-none ${camActive ? "block" : "hidden"}`}
        />

        {/* Subtle HUD reticle frame corners */}
        <span className="pointer-events-none absolute top-2.5 left-2.5 w-6 h-6 border-t-2 border-l-2 border-[#00D9F5]/60" />
        <span className="pointer-events-none absolute top-2.5 right-2.5 w-6 h-6 border-t-2 border-r-2 border-[#00D9F5]/60" />
        <span className="pointer-events-none absolute bottom-2.5 left-2.5 w-6 h-6 border-b-2 border-l-2 border-[#00D9F5]/60" />
        <span className="pointer-events-none absolute bottom-2.5 right-2.5 w-6 h-6 border-b-2 border-r-2 border-[#00D9F5]/60" />

        {/* Top HUD Bar */}
        <div className="absolute top-3 left-3 right-3 flex items-center justify-between gap-2 z-10 pointer-events-none">
          <div className={`px-2.5 py-1 rounded-md border text-[11px] font-mono font-bold tracking-wider uppercase flex items-center gap-1.5 backdrop-blur ${toneStyle}`}>
            <span
              className={`w-2 h-2 rounded-full ${
                hudState.tone === "critical"
                  ? "bg-[#FF4057] animate-pulse"
                  : hudState.tone === "warning"
                  ? "bg-[#FFB020] animate-pulse"
                  : hudState.tone === "teal"
                  ? "bg-[#00D6A0]"
                  : hudState.tone === "cyan"
                  ? "bg-[#00D9F5]"
                  : "bg-[#91A1B7]"
              }`}
            />
            {hudState.code}
          </div>

          <div className="flex items-center gap-1.5">
            {analyzing && (
              <span className="px-2 py-0.5 rounded bg-[#00D9F5]/20 border border-[#00D9F5]/50 text-[#00D9F5] text-[10px] font-mono uppercase">
                Inferring…
              </span>
            )}
            {lastResult?.is_simulated ? (
              <span className="px-2 py-0.5 rounded bg-[#00D9F5]/15 border border-[#00D9F5]/50 text-[#00D9F5] text-[10px] font-mono font-semibold uppercase tracking-wider backdrop-blur">
                SIMULATED
              </span>
            ) : camActive ? (
              <span className="px-2 py-0.5 rounded bg-[#00D6A0]/15 border border-[#00D6A0]/50 text-[#00D6A0] text-[10px] font-mono font-semibold uppercase tracking-wider backdrop-blur">
                LIVE FEED
              </span>
            ) : null}
          </div>
        </div>

        {/* Empty / Offline Display */}
        {!camActive && (
          <div className="text-center px-6 space-y-2.5 max-w-md z-[2]">
            <div className="w-14 h-14 mx-auto rounded-2xl border border-[#1D2B3D] bg-[#0B1220] flex items-center justify-center">
              {!pipelineOnline || camError ? (
                <ShieldAlert className="w-7 h-7 text-[#FF4057]" />
              ) : (
                <CameraOff className="w-7 h-7 text-[#91A1B7]" />
              )}
            </div>
            <p className="text-sm font-mono font-bold tracking-wider text-[#E8F0FA]">
              {hudState.code}
            </p>
            <p className="text-xs text-[#91A1B7] leading-relaxed">
              {camError || hudState.detail}. Live webcam runs real 478-point MediaPipe FaceLandmarker inference for EAR, MAR, and PnP head pose. No fake metrics are generated when offline.
            </p>
            {lastResult?.is_simulated && lastResult?.face_detected && (
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-lg bg-[#00D9F5]/10 border border-[#00D9F5]/30 text-[11px] font-mono text-[#00D9F5]">
                Last SIM frame: EAR {lastResult.ear_avg ?? "--"} • MAR {lastResult.mar ?? "--"} • Yaw {lastResult.head_yaw ?? "--"}°
              </div>
            )}
          </div>
        )}

        {/* Active Warning Overlay Banner */}
        {lastResult?.warning_message && (
          <div className="absolute bottom-3 left-3 right-3 z-10 bg-[#FF4057]/20 border border-[#FF4057]/70 rounded-lg px-3 py-2 text-xs text-[#E8F0FA] flex items-center gap-2 backdrop-blur-md">
            <AlertTriangle className="w-4 h-4 shrink-0 text-[#FF4057]" />
            <span className="font-medium truncate">{lastResult.warning_message}</span>
          </div>
        )}
      </div>

      {camError && (
        <div className="p-3 rounded-lg bg-[#FF4057]/10 border border-[#FF4057]/40 text-[#FF4057] text-xs flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{camError}</span>
        </div>
      )}

      {/* Primary Camera Controls */}
      <div className="flex flex-wrap items-center gap-2">
        {!camActive ? (
          <button type="button" onClick={startCamera} className="btn-primary text-xs">
            <Camera className="w-4 h-4" /> Start Webcam
          </button>
        ) : (
          <>
            <button type="button" onClick={captureAndAnalyze} disabled={analyzing} className="btn-primary text-xs">
              <Eye className="w-4 h-4" /> Analyze Frame
            </button>
            <button
              type="button"
              onClick={toggleAutoLoop}
              className={autoRunning ? "btn-danger text-xs" : "btn-teal text-xs"}
            >
              {autoRunning ? <Square className="w-4 h-4" /> : <Play className="w-4 h-4" />}
              {autoRunning ? "Stop Live Loop" : "Auto Loop (2s)"}
            </button>
            <button type="button" onClick={stopCamera} className="btn-secondary text-xs">
              <CameraOff className="w-4 h-4" /> Stop Camera
            </button>
          </>
        )}
        <span className="ml-auto text-[11px] font-mono text-[#91A1B7]">
          Closed Streak: <strong className="text-[#E8F0FA]">{lastResult?.consecutive_closed_frames ?? 0}</strong> frames
        </span>
      </div>

      {/* Clearly Separated Simulation Triggers */}
      <div className="p-3 rounded-xl bg-[#0B1220] border border-[#1D2B3D] space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-[11px] font-mono font-semibold uppercase tracking-wider text-[#00D9F5]">
            Simulation Test Triggers (Persisted as is_simulated=true)
          </p>
          <span className="text-[10px] font-mono text-[#91A1B7]">
            For verifying alerts without webcam
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={analyzing}
            onClick={() =>
              runSimulatedFrame(
                { simulated_face_detected: true, simulated_ear: 0.31, simulated_mar: 0.16, simulated_yaw: 2, simulated_pitch: -1, simulated_objects: [] },
                "Attentive (EAR 0.31)"
              )
            }
            className="btn-secondary text-xs py-1.5 border-[#00D6A0]/35 text-[#00D6A0] hover:bg-[#00D6A0]/10"
          >
            <ScanFace className="w-3.5 h-3.5" /> Attentive
          </button>
          <button
            type="button"
            disabled={analyzing}
            onClick={() =>
              runSimulatedFrame(
                { simulated_face_detected: true, simulated_ear: 0.13, simulated_mar: 0.19, simulated_yaw: 0, simulated_pitch: 8, simulated_objects: [] },
                "Eyes Closed (EAR 0.13)"
              )
            }
            className="btn-secondary text-xs py-1.5 border-[#FFB020]/40 text-[#FFB020] hover:bg-[#FFB020]/10"
          >
            <Eye className="w-3.5 h-3.5" /> Eyes Closed
          </button>
          <button
            type="button"
            disabled={analyzing}
            onClick={() =>
              runSimulatedFrame(
                { simulated_face_detected: true, simulated_ear: 0.27, simulated_mar: 0.72, simulated_yaw: 0, simulated_pitch: 5, simulated_objects: [] },
                "Yawn (MAR 0.72)"
              )
            }
            className="btn-secondary text-xs py-1.5 border-[#FFB020]/40 text-[#FFB020] hover:bg-[#FFB020]/10"
          >
            <Wind className="w-3.5 h-3.5" /> Yawn (MAR 0.72)
          </button>
          <button
            type="button"
            disabled={analyzing}
            onClick={() =>
              runSimulatedFrame(
                { simulated_face_detected: true, simulated_ear: 0.29, simulated_mar: 0.18, simulated_yaw: 35, simulated_pitch: -4, simulated_objects: [] },
                "Head Turned (Yaw 35°)"
              )
            }
            className="btn-secondary text-xs py-1.5 border-[#FFB020]/40 text-[#FFB020] hover:bg-[#FFB020]/10"
          >
            <Compass className="w-3.5 h-3.5" /> Head Turned
          </button>
          <button
            type="button"
            disabled={analyzing}
            onClick={() =>
              runSimulatedFrame(
                { simulated_face_detected: true, simulated_ear: 0.28, simulated_mar: 0.18, simulated_yaw: 12, simulated_pitch: 14, simulated_objects: ["cell phone"] },
                "Phone Distraction"
              )
            }
            className="btn-secondary text-xs py-1.5 border-[#FF4057]/45 text-[#FF4057] hover:bg-[#FF4057]/10"
          >
            <Smartphone className="w-3.5 h-3.5" /> Phone Distraction
          </button>
          <button
            type="button"
            disabled={analyzing}
            onClick={() =>
              runSimulatedFrame(
                { simulated_face_detected: false, simulated_objects: [] },
                "No Face"
              )
            }
            className="btn-secondary text-xs py-1.5 border-[#91A1B7]/40 text-[#91A1B7]"
          >
            No Face
          </button>
        </div>
      </div>
    </div>
  );
}
