import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BellRing,
  Compass,
  Eye,
  Info,
  Save,
  Sliders,
  Volume2,
  VolumeX,
  Wind,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import CameraMonitor from "../components/CameraMonitor";
import StatusBadge from "../components/StatusBadge";
import { playAudioAlarm, resetAlarmCooldown } from "../utils/audioAlarm";

const TOOLTIP_STYLE = {
  backgroundColor: "#0B1220",
  border: "1px solid #1D2B3D",
  borderRadius: "10px",
  fontSize: "11px",
  color: "#E8F0FA",
};

function AlertnessGauge({ value, statusLabel }) {
  const numeric = value != null && Number.isFinite(Number(value)) ? Math.max(0, Math.min(100, Number(value))) : null;
  const r = 46;
  const c = 2 * Math.PI * r;
  const dash = numeric != null ? (numeric / 100) * c : 0;
  const color =
    numeric == null ? "#1D2B3D" : numeric >= 75 ? "#00D6A0" : numeric >= 50 ? "#FFB020" : "#FF4057";
  const textColor =
    numeric == null ? "text-[#91A1B7]" : numeric >= 75 ? "text-[#00D6A0]" : numeric >= 50 ? "text-[#FFB020]" : "text-[#FF4057]";

  return (
    <div className="flex items-center gap-4">
      <div className="relative w-28 h-28 shrink-0">
        <svg viewBox="0 0 112 112" className="w-full h-full -rotate-90">
          <circle cx="56" cy="56" r={r} fill="none" stroke="#1D2B3D" strokeWidth="9" />
          <circle
            cx="56"
            cy="56"
            r={r}
            fill="none"
            stroke={color}
            strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray={`${dash} ${c}`}
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className={`text-2xl font-mono font-bold tabular-nums ${textColor}`}>
            {numeric != null ? Math.round(numeric) : "—"}
          </span>
          <span className="text-[10px] font-mono uppercase text-[#91A1B7]">/ 100</span>
        </div>
      </div>
      <div className="space-y-1 min-w-0">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7]">
          Driver Alertness Index
        </p>
        <p className={`text-sm font-mono font-bold uppercase truncate ${textColor}`}>
          {statusLabel}
        </p>
        <p className="text-[11px] text-[#91A1B7] leading-snug">
          Computed deterministically from EAR, MAR, closed streak, head pose, and phone detection. Never shown when offline or no face.
        </p>
      </div>
    </div>
  );
}

function StateChip({ label, value, tone = "muted" }) {
  const cls = {
    teal: "border-[#00D6A0]/40 bg-[#00D6A0]/10 text-[#00D6A0]",
    warning: "border-[#FFB020]/40 bg-[#FFB020]/10 text-[#FFB020]",
    critical: "border-[#FF4057]/45 bg-[#FF4057]/12 text-[#FF4057]",
    cyan: "border-[#00D9F5]/40 bg-[#00D9F5]/10 text-[#00D9F5]",
    muted: "border-[#1D2B3D] bg-[#0B1220] text-[#91A1B7]",
  }[tone];
  return (
    <div className={`px-2.5 py-2 rounded-lg border ${cls}`}>
      <p className="text-[9px] font-mono uppercase tracking-wider opacity-80">{label}</p>
      <p className="text-[11px] font-mono font-bold uppercase mt-0.5 truncate">{value}</p>
    </div>
  );
}

export default function DriverMonitoringPage() {
  const { notify } = useToast();
  const [vehicles, setVehicles] = useState([]);
  const [vehicleId, setVehicleId] = useState("");
  const [history, setHistory] = useState([]);
  const [modelStatus, setModelStatus] = useState(null);
  const [latest, setLatest] = useState(null);
  const [camInfo, setCamInfo] = useState({ camActive: false, camError: "", pipelineOnline: true });

  const [audioEnabled, setAudioEnabled] = useState(true);
  const [audioVolume, setAudioVolume] = useState(0.7);
  const [lastAlarm, setLastAlarm] = useState(null);

  const [thresholds, setThresholds] = useState({
    ear_closed_threshold: 0.22,
    mar_yawn_threshold: 0.6,
    head_yaw_threshold_deg: 28,
    head_pitch_threshold_deg: 22,
    consecutive_closed_frames_drowsy: 3,
    consecutive_closed_frames_critical: 6,
    yolo_confidence_threshold: 0.35,
  });
  const [saving, setSaving] = useState(false);

  const loadAll = useCallback(async () => {
    try {
      const [vehRes, histRes, modRes, thRes] = await Promise.all([
        api.get("/api/vehicles"),
        api.get("/api/monitoring/history?limit=30"),
        api.get("/api/monitoring/models-status"),
        api.get("/api/monitoring/thresholds"),
      ]);
      const vehs = vehRes.data || [];
      setVehicles(vehs);
      if (vehs[0] && !vehicleId) setVehicleId(String(vehs[0].id));
      const rows = histRes.data || [];
      setHistory(rows);
      if (!latest && rows[0]) setLatest(rows[0]);
      setModelStatus(modRes.data);
      setThresholds((prev) => ({ ...prev, ...thRes.data }));
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load monitoring module"), "error");
    }
  }, [notify, vehicleId, latest]);

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleAnalysis = useCallback(
    (resData) => {
      setLatest(resData);
      setHistory((prev) => [resData, ...prev].slice(0, 30));
    },
    []
  );

  const handleSaveThresholds = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.put("/api/monitoring/thresholds", {
        ear_closed_threshold: Number(thresholds.ear_closed_threshold),
        mar_yawn_threshold: Number(thresholds.mar_yawn_threshold),
        head_yaw_threshold_deg: Number(thresholds.head_yaw_threshold_deg),
        head_pitch_threshold_deg: Number(thresholds.head_pitch_threshold_deg),
        consecutive_closed_frames_drowsy: Number(thresholds.consecutive_closed_frames_drowsy),
        consecutive_closed_frames_critical: Number(thresholds.consecutive_closed_frames_critical),
        yolo_confidence_threshold: Number(thresholds.yolo_confidence_threshold),
      });
      setThresholds((prev) => ({ ...prev, ...res.data }));
      notify("Monitoring thresholds saved to database", "success");
    } catch (err) {
      notify(getErrorMessage(err, "Only drivers/admins can update thresholds"), "error");
    } finally {
      setSaving(false);
    }
  };

  const handleTestAlarm = (level) => {
    resetAlarmCooldown();
    const played = playAudioAlarm({ level, volume: audioVolume, muted: !audioEnabled, cooldownMs: 0 });
    if (played) {
      setLastAlarm({ level, reason: `Manual ${level} audio test`, at: new Date().toISOString() });
      notify(`Played ${level} audio alarm test`, "info");
    } else {
      notify("Audio alarm is muted or unavailable in this browser", "warning");
    }
  };

  const activePipelineOnline = Boolean(modelStatus?.ai_pipeline_online);
  const current = latest || history[0] || null;
  const isOfflineRes = current?.ai_pipeline_status === "offline";
  const faceOk = Boolean(current?.face_detected) && !isOfflineRes;
  const earPct =
    current?.ear_avg != null ? Math.min(100, Math.round((Number(current.ear_avg) / 0.4) * 100)) : 0;
  const marPct =
    current?.mar != null ? Math.min(100, Math.round((Number(current.mar) / 1.0) * 100)) : 0;
  const earThreshNum = Number(thresholds.ear_closed_threshold) || 0.22;
  const marThreshNum = Number(thresholds.mar_yawn_threshold) || 0.6;
  const yawThreshNum = Number(thresholds.head_yaw_threshold_deg) || 28;
  const pitchThreshNum = Number(thresholds.head_pitch_threshold_deg) || 22;

  const headTurned =
    faceOk &&
    ((current?.head_yaw != null && Math.abs(current.head_yaw) >= yawThreshNum) ||
      (current?.head_pitch != null && Math.abs(current.head_pitch) >= pitchThreshNum));

  const chartData = [...history]
    .reverse()
    .map((h) => ({
      time: new Date(h.created_at).toLocaleTimeString([], { hour12: false, minute: "2-digit", second: "2-digit" }),
      ear: h.ear_avg != null ? Number(h.ear_avg.toFixed(3)) : null,
      mar: h.mar != null ? Number(h.mar.toFixed(3)) : null,
      alertness: h.alertness_index != null ? Number(h.alertness_index) : null,
    }));

  const alertnessStatusText = !activePipelineOnline
    ? "AI PIPELINE OFFLINE"
    : !current
    ? "NO DATA"
    : isOfflineRes
    ? "AI PIPELINE OFFLINE"
    : !faceOk
    ? "NO FACE"
    : (current.fatigue_status || "unknown").replace(/_/g, " ");

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">AI Driver Monitoring HUD</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Real-time MediaPipe FaceLandmarker EAR, MAR & PnP head pose inference with Eye-State CNN & YOLO detection
          </p>
        </div>
        <div className="flex items-center gap-2">
          {vehicles.length > 0 && (
            <select
              className="input-field w-auto py-1.5 text-xs"
              value={vehicleId}
              onChange={(e) => setVehicleId(e.target.value)}
            >
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.plate_number} ({v.make} {v.model})
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Top Strict Detection Status Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2.5">
        <StateChip
          label="Camera"
          value={camInfo.camError ? "OFFLINE" : camInfo.camActive ? "ACTIVE" : current?.is_simulated ? "SIMULATED" : "OFFLINE"}
          tone={camInfo.camError ? "critical" : camInfo.camActive ? "teal" : current?.is_simulated ? "cyan" : "muted"}
        />
        <StateChip
          label="AI Pipeline"
          value={activePipelineOnline && !isOfflineRes ? "ONLINE" : "OFFLINE"}
          tone={activePipelineOnline && !isOfflineRes ? "teal" : "critical"}
        />
        <StateChip
          label="Face"
          value={!current || isOfflineRes ? "NO DATA" : faceOk ? "DETECTED" : "NO FACE"}
          tone={faceOk ? "teal" : current ? "warning" : "muted"}
        />
        <StateChip
          label="Left Eye"
          value={!faceOk ? "NO DETECT" : current.left_eye_detected ? "DETECTED" : "MISSING"}
          tone={faceOk && current.left_eye_detected ? "teal" : "muted"}
        />
        <StateChip
          label="Right Eye"
          value={!faceOk ? "NO DETECT" : current.right_eye_detected ? "DETECTED" : "MISSING"}
          tone={faceOk && current.right_eye_detected ? "teal" : "muted"}
        />
        <StateChip
          label="Mouth"
          value={!faceOk ? "NO DETECT" : current.mouth_detected ? "DETECTED" : "MISSING"}
          tone={faceOk && current.mouth_detected ? "cyan" : "muted"}
        />
        <StateChip
          label="Fatigue"
          value={alertnessStatusText}
          tone={
            !activePipelineOnline || isOfflineRes || current?.fatigue_status === "critical_fatigue"
              ? "critical"
              : !faceOk || current?.fatigue_status === "fatigued" || current?.fatigue_status === "mild_fatigue"
              ? "warning"
              : current?.fatigue_status === "alert"
              ? "teal"
              : "muted"
          }
        />
        <StateChip
          label="Audio Alarm"
          value={audioEnabled ? `ARMED ${Math.round(audioVolume * 100)}%` : "MUTED"}
          tone={audioEnabled ? "cyan" : "muted"}
        />
      </div>

      {/* Main HUD Grid: Camera Left, Metrics Right */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 dg-card p-4">
          <CameraMonitor
            vehicleId={vehicleId ? Number(vehicleId) : null}
            modelStatus={modelStatus}
            audioEnabled={audioEnabled}
            audioVolume={audioVolume}
            onAnalysis={handleAnalysis}
            onAlarmTriggered={setLastAlarm}
            onStateChange={(info) =>
              setCamInfo({
                camActive: info.camActive,
                camError: info.camError,
                pipelineOnline: info.pipelineOnline,
              })
            }
          />
        </div>

        <div className="xl:col-span-5 space-y-4">
          {/* Alertness Gauge Card */}
          <div className="dg-card p-4">
            <AlertnessGauge value={faceOk ? current?.alertness_index : null} statusLabel={alertnessStatusText} />
          </div>

          {/* EAR & MAR Side-by-Side */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="dg-card p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
                  <Eye className="w-3.5 h-3.5 text-[#00D9F5]" /> Eye Aspect Ratio
                </p>
                <span className="text-[10px] font-mono text-[#91A1B7]">Thr {earThreshNum.toFixed(2)}</span>
              </div>
              <p className="text-2xl font-mono font-bold tabular-nums text-[#E8F0FA]">
                {faceOk && current?.ear_avg != null ? current.ear_avg.toFixed(3) : "—"}
              </p>
              <div className="h-2 rounded-full bg-[#070B12] border border-[#1D2B3D] overflow-hidden relative">
                <div
                  className={`h-full transition-all duration-200 ${
                    !faceOk
                      ? "bg-[#1D2B3D]"
                      : current?.ear_avg < earThreshNum
                      ? "bg-[#FF4057]"
                      : "bg-[#00D6A0]"
                  }`}
                  style={{ width: `${faceOk ? earPct : 0}%` }}
                />
                <div
                  className="absolute top-0 bottom-0 w-0.5 bg-[#FFB020]"
                  style={{ left: `${Math.min(100, (earThreshNum / 0.4) * 100)}%` }}
                />
              </div>
              <div className="flex justify-between text-[11px] font-mono text-[#91A1B7]">
                <span>L: {faceOk && current?.ear_left != null ? current.ear_left.toFixed(3) : "—"}</span>
                <span>R: {faceOk && current?.ear_right != null ? current.ear_right.toFixed(3) : "—"}</span>
              </div>
            </div>

            <div className="dg-card p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
                  <Wind className="w-3.5 h-3.5 text-[#00D9F5]" /> Mouth Aspect Ratio
                </p>
                <span className="text-[10px] font-mono text-[#91A1B7]">Thr {marThreshNum.toFixed(2)}</span>
              </div>
              <p className="text-2xl font-mono font-bold tabular-nums text-[#E8F0FA]">
                {faceOk && current?.mar != null ? current.mar.toFixed(3) : "—"}
              </p>
              <div className="h-2 rounded-full bg-[#070B12] border border-[#1D2B3D] overflow-hidden relative">
                <div
                  className={`h-full transition-all duration-200 ${
                    !faceOk
                      ? "bg-[#1D2B3D]"
                      : current?.mar >= marThreshNum
                      ? "bg-[#FFB020]"
                      : "bg-[#00D9F5]"
                  }`}
                  style={{ width: `${faceOk ? marPct : 0}%` }}
                />
                <div
                  className="absolute top-0 bottom-0 w-0.5 bg-[#FFB020]"
                  style={{ left: `${Math.min(100, marThreshNum * 100)}%` }}
                />
              </div>
              <p className="text-[11px] font-mono text-[#91A1B7]">
                {!faceOk
                  ? "Awaiting landmark detection"
                  : current?.mar >= marThreshNum
                  ? "Yawn threshold exceeded"
                  : "Mouth closed / normal"}
              </p>
            </div>
          </div>

          {/* Head Pose Orientation Card */}
          <div className="dg-card p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
                <Compass className="w-3.5 h-3.5 text-[#00D9F5]" /> Head Pose Orientation (PnP)
              </p>
              <StatusBadge
                value={!faceOk ? "no_face" : headTurned ? "head_turned" : "alert"}
                label={!faceOk ? "NO FACE" : headTurned ? "TURNED" : "FORWARD"}
              />
            </div>
            <div className="grid grid-cols-3 gap-2 text-center">
              <div className="dg-inset p-2">
                <p className="text-[10px] font-mono text-[#91A1B7]">YAW</p>
                <p className="text-base font-mono font-bold text-[#E8F0FA] tabular-nums">
                  {faceOk && current?.head_yaw != null ? `${current.head_yaw}°` : "—"}
                </p>
              </div>
              <div className="dg-inset p-2">
                <p className="text-[10px] font-mono text-[#91A1B7]">PITCH</p>
                <p className="text-base font-mono font-bold text-[#E8F0FA] tabular-nums">
                  {faceOk && current?.head_pitch != null ? `${current.head_pitch}°` : "—"}
                </p>
              </div>
              <div className="dg-inset p-2">
                <p className="text-[10px] font-mono text-[#91A1B7]">ROLL</p>
                <p className="text-base font-mono font-bold text-[#E8F0FA] tabular-nums">
                  {faceOk && current?.head_roll != null ? `${current.head_roll}°` : "—"}
                </p>
              </div>
            </div>
          </div>

          {/* Audio Warning Controls */}
          <div className="dg-card p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
                <BellRing className="w-3.5 h-3.5 text-[#FFB020]" /> Audio Warning Controls
              </p>
              <button
                type="button"
                onClick={() => setAudioEnabled((v) => !v)}
                className={`px-2.5 py-1 rounded-lg border text-[11px] font-mono font-semibold flex items-center gap-1.5 transition ${
                  audioEnabled
                    ? "bg-[#00D6A0]/15 border-[#00D6A0]/40 text-[#00D6A0]"
                    : "bg-[#131F31] border-[#1D2B3D] text-[#91A1B7]"
                }`}
              >
                {audioEnabled ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
                {audioEnabled ? "Enabled" : "Muted"}
              </button>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-[11px] font-mono text-[#91A1B7] w-12">VOL</span>
              <input
                type="range"
                min="0.1"
                max="1"
                step="0.05"
                value={audioVolume}
                onChange={(e) => setAudioVolume(Number(e.target.value))}
                className="flex-1 accent-[#00D9F5]"
              />
              <span className="text-xs font-mono text-[#E8F0FA] w-10 text-right tabular-nums">
                {Math.round(audioVolume * 100)}%
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handleTestAlarm("warning")}
                className="btn-warning text-[11px] py-1.5 flex-1"
              >
                Test Warning Tone
              </button>
              <button
                type="button"
                onClick={() => handleTestAlarm("critical")}
                className="btn-danger text-[11px] py-1.5 flex-1"
              >
                Test Critical Siren
              </button>
            </div>
            {lastAlarm && (
              <p className="text-[10px] font-mono text-[#91A1B7] truncate">
                Last alarm: <span className="text-[#FFB020]">{lastAlarm.level.toUpperCase()}</span> @{" "}
                {new Date(lastAlarm.at).toLocaleTimeString()} — {lastAlarm.reason}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Real-time EAR / MAR Telemetry Graph + Config + Backends */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Activity className="w-4 h-4 text-[#00D9F5]" /> Real-Time Driver Biometric Telemetry
            </h3>
            <span className="text-[10px] font-mono text-[#91A1B7]">
              Persisted EAR / MAR vs Thresholds (Null gaps = No Face / Offline)
            </span>
          </div>
          {chartData.length ? (
            <div className="h-64">
              <ResponsiveContainer>
                <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1D2B3D" />
                  <XAxis dataKey="time" stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
                  <YAxis stroke="#91A1B7" domain={[0, 1]} tick={{ fontSize: 10, fill: "#91A1B7" }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <ReferenceLine y={earThreshNum} stroke="#FF4057" strokeDasharray="4 4" label={{ value: "EAR min", fill: "#FF4057", fontSize: 10 }} />
                  <ReferenceLine y={marThreshNum} stroke="#FFB020" strokeDasharray="4 4" label={{ value: "MAR yawn", fill: "#FFB020", fontSize: 10 }} />
                  <Line type="monotone" dataKey="ear" name="EAR" stroke="#00D6A0" strokeWidth={2.2} dot={{ r: 2 }} connectNulls={false} />
                  <Line type="monotone" dataKey="mar" name="MAR" stroke="#00D9F5" strokeWidth={2} dot={{ r: 2 }} connectNulls={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-xs text-[#91A1B7] border border-dashed border-[#1D2B3D] rounded-lg">
              No driver monitoring samples yet. Start webcam or trigger a labeled simulation frame.
            </div>
          )}
        </div>

        <div className="space-y-4">
          <form onSubmit={handleSaveThresholds} className="dg-card p-4 space-y-3">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#00D9F5]" /> Inference Thresholds
            </h3>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <label className="block text-[#91A1B7] mb-1">EAR Closed</label>
                <input
                  type="number"
                  step="0.01"
                  min="0.1"
                  max="0.4"
                  className="input-field py-1.5"
                  value={thresholds.ear_closed_threshold}
                  onChange={(e) => setThresholds((s) => ({ ...s, ear_closed_threshold: e.target.value }))}
                />
              </div>
              <div>
                <label className="block text-[#91A1B7] mb-1">MAR Yawn</label>
                <input
                  type="number"
                  step="0.05"
                  min="0.3"
                  max="1.2"
                  className="input-field py-1.5"
                  value={thresholds.mar_yawn_threshold}
                  onChange={(e) => setThresholds((s) => ({ ...s, mar_yawn_threshold: e.target.value }))}
                />
              </div>
              <div>
                <label className="block text-[#91A1B7] mb-1">Max Yaw (°)</label>
                <input
                  type="number"
                  min="10"
                  max="60"
                  className="input-field py-1.5"
                  value={thresholds.head_yaw_threshold_deg}
                  onChange={(e) => setThresholds((s) => ({ ...s, head_yaw_threshold_deg: e.target.value }))}
                />
              </div>
              <div>
                <label className="block text-[#91A1B7] mb-1">Max Pitch (°)</label>
                <input
                  type="number"
                  min="10"
                  max="50"
                  className="input-field py-1.5"
                  value={thresholds.head_pitch_threshold_deg}
                  onChange={(e) => setThresholds((s) => ({ ...s, head_pitch_threshold_deg: e.target.value }))}
                />
              </div>
              <div>
                <label className="block text-[#91A1B7] mb-1">Drowsy Frames</label>
                <input
                  type="number"
                  min="1"
                  max="30"
                  className="input-field py-1.5"
                  value={thresholds.consecutive_closed_frames_drowsy}
                  onChange={(e) => setThresholds((s) => ({ ...s, consecutive_closed_frames_drowsy: e.target.value }))}
                />
              </div>
              <div>
                <label className="block text-[#91A1B7] mb-1">Critical Frames</label>
                <input
                  type="number"
                  min="2"
                  max="60"
                  className="input-field py-1.5"
                  value={thresholds.consecutive_closed_frames_critical}
                  onChange={(e) => setThresholds((s) => ({ ...s, consecutive_closed_frames_critical: e.target.value }))}
                />
              </div>
            </div>
            <button type="submit" disabled={saving} className="btn-primary w-full text-xs">
              <Save className="w-3.5 h-3.5" /> {saving ? "Saving..." : "Save Thresholds"}
            </button>
          </form>

          <div className="dg-card p-4 space-y-2 text-xs">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Info className="w-4 h-4 text-[#FFB020]" /> Active ML Backends
            </h3>
            {modelStatus ? (
              <div className="space-y-1.5 text-[#91A1B7]">
                <p>
                  Landmarks:{" "}
                  <code className={activePipelineOnline ? "text-[#00D6A0]" : "text-[#FF4057]"}>
                    {modelStatus.landmark_detector.active_backend}
                  </code>
                </p>
                <p>
                  Eye CNN: <code className="text-[#00D9F5]">{modelStatus.eye_state_cnn.active_backend}</code>
                </p>
                <p>
                  YOLO: <code className="text-[#FFB020]">{modelStatus.yolo_object_detector.active_backend}</code>
                </p>
                <p className="text-[11px] pt-1 leading-relaxed">
                  {modelStatus.landmark_detector.limitations}
                </p>
              </div>
            ) : (
              <p className="text-[#91A1B7]">Loading runtime backends…</p>
            )}
          </div>
        </div>
      </div>

      {/* Monitoring Event History */}
      <div className="dg-card p-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Monitoring Event History</h3>
          <span className="text-[11px] font-mono text-[#91A1B7]">{history.length} recent records</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-2 pr-3">Time</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2 pr-3">Face</th>
                <th className="py-2 pr-3">EAR</th>
                <th className="py-2 pr-3">MAR</th>
                <th className="py-2 pr-3">Alertness</th>
                <th className="py-2 pr-3">Head Pose</th>
                <th className="py-2 pr-3">Drowsiness</th>
                <th className="py-2 pr-3">Distraction</th>
                <th className="py-2">Warning</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {history.map((h) => (
                <tr key={h.id} className="hover:bg-[#131F31]/60 transition">
                  <td className="py-2 pr-3 whitespace-nowrap font-mono text-[#91A1B7]">
                    {new Date(h.created_at).toLocaleTimeString()}
                  </td>
                  <td className="py-2 pr-3">
                    {h.is_simulated ? (
                      <StatusBadge value="simulated" />
                    ) : (
                      <StatusBadge value="hardware" label="WEBCAM" />
                    )}
                  </td>
                  <td className="py-2 pr-3 font-mono">{h.face_detected ? "YES" : "NO"}</td>
                  <td className="py-2 pr-3 font-mono tabular-nums">{h.ear_avg != null ? h.ear_avg.toFixed(3) : "—"}</td>
                  <td className="py-2 pr-3 font-mono tabular-nums">{h.mar != null ? h.mar.toFixed(3) : "—"}</td>
                  <td className="py-2 pr-3 font-mono tabular-nums">
                    {h.alertness_index != null ? `${Math.round(h.alertness_index)}%` : "—"}
                  </td>
                  <td className="py-2 pr-3 font-mono whitespace-nowrap text-[#91A1B7]">
                    {h.head_yaw != null ? `Y:${h.head_yaw}° P:${h.head_pitch}°` : "—"}
                  </td>
                  <td className="py-2 pr-3"><StatusBadge value={h.drowsiness_status} /></td>
                  <td className="py-2 pr-3"><StatusBadge value={h.distraction_status} /></td>
                  <td className="py-2 text-[#91A1B7] max-w-xs truncate">{h.warning_message || "—"}</td>
                </tr>
              ))}
              {!history.length && (
                <tr>
                  <td colSpan={10} className="py-6 text-center text-[#91A1B7]">
                    No monitoring records logged yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
