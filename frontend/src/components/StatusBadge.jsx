const STYLE_MAP = {
  // Incident workflow statuses
  detected: "bg-[#FFB020]/15 text-[#FFB020] border-[#FFB020]/40",
  verification_required: "bg-[#FFB020]/20 text-[#FFB020] border-[#FFB020]/50",
  confirmed: "bg-[#FF4057]/18 text-[#FF6B7D] border-[#FF4057]/50",
  dispatched: "bg-[#00D9F5]/15 text-[#00D9F5] border-[#00D9F5]/45",
  responding: "bg-[#00D9F5]/20 text-[#5CE8FA] border-[#00D9F5]/50",
  arrived: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/45",
  resolved: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  false_alarm: "bg-[#91A1B7]/10 text-[#91A1B7] border-[#91A1B7]/30",
  // Severity
  low: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  medium: "bg-[#FFB020]/15 text-[#FFB020] border-[#FFB020]/40",
  high: "bg-[#FF4057]/20 text-[#FF6B7D] border-[#FF4057]/55",
  critical: "bg-[#FF4057]/20 text-[#FF6B7D] border-[#FF4057]/55",
  // Fleet / Resources / Connectivity
  available: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  active: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  online: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  hardware: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  busy: "bg-[#FFB020]/15 text-[#FFB020] border-[#FFB020]/40",
  inactive: "bg-[#91A1B7]/12 text-[#91A1B7] border-[#91A1B7]/30",
  suspended: "bg-[#FF4057]/15 text-[#FF6B7D] border-[#FF4057]/40",
  unavailable: "bg-[#FF4057]/15 text-[#FF6B7D] border-[#FF4057]/45",
  offline: "bg-[#FF4057]/15 text-[#FF6B7D] border-[#FF4057]/40",
  maintenance: "bg-[#FFB020]/15 text-[#FFB020] border-[#FFB020]/40",
  en_route: "bg-[#00D9F5]/15 text-[#00D9F5] border-[#00D9F5]/45",
  on_scene: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/45",
  // Notifications
  delivered: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/40",
  sent: "bg-[#00D9F5]/15 text-[#00D9F5] border-[#00D9F5]/40",
  pending: "bg-[#FFB020]/15 text-[#FFB020] border-[#FFB020]/40",
  failed: "bg-[#FF4057]/15 text-[#FF6B7D] border-[#FF4057]/45",
  cancelled: "bg-[#91A1B7]/10 text-[#91A1B7] border-[#91A1B7]/30",
  unconfigured: "bg-[#FFB020]/12 text-[#FFB020] border-[#FFB020]/35",
  // AI Driver Monitoring (strict truthful states)
  normal: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/45",
  alert: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/45",
  attentive: "bg-[#00D6A0]/15 text-[#00D6A0] border-[#00D6A0]/45",
  mild_fatigue: "bg-[#FFB020]/15 text-[#FFB020] border-[#FFB020]/45",
  drowsy: "bg-[#FFB020]/20 text-[#FFB020] border-[#FFB020]/50",
  fatigued: "bg-[#FFB020]/20 text-[#FFB020] border-[#FFB020]/50",
  head_turned: "bg-[#FFB020]/18 text-[#FFB020] border-[#FFB020]/45",
  critical_drowsiness: "bg-[#FF4057]/20 text-[#FF6B7D] border-[#FF4057]/55",
  critical_fatigue: "bg-[#FF4057]/20 text-[#FF6B7D] border-[#FF4057]/55",
  phone_detected: "bg-[#FF4057]/20 text-[#FF6B7D] border-[#FF4057]/55",
  face_not_detected: "bg-[#FFB020]/18 text-[#FFB020] border-[#FFB020]/45",
  no_face: "bg-[#FFB020]/18 text-[#FFB020] border-[#FFB020]/45",
  camera_offline: "bg-[#FF4057]/15 text-[#FF6B7D] border-[#FF4057]/45",
  ai_pipeline_offline: "bg-[#FF4057]/18 text-[#FF6B7D] border-[#FF4057]/50",
  unknown: "bg-[#91A1B7]/12 text-[#91A1B7] border-[#91A1B7]/30",
  simulated: "bg-[#00D9F5]/12 text-[#00D9F5] border-[#00D9F5]/40",
};

export default function StatusBadge({ value, label, pulse = false }) {
  const key = String(value || "").toLowerCase();
  const cls = STYLE_MAP[key] || "bg-[#91A1B7]/12 text-[#91A1B7] border-[#91A1B7]/30";
  const text = label || String(value || "unknown").replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-semibold uppercase tracking-wider border whitespace-nowrap ${cls}`}
    >
      {pulse && <span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" />}
      {text}
    </span>
  );
}
