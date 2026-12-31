export default function MetricCard({
  title,
  value,
  subtitle,
  icon: Icon,
  accent = "cyan",
  badge,
}) {
  const accents = {
    cyan: "text-[#00D9F5] bg-[#00D9F5]/10 border-[#00D9F5]/30",
    teal: "text-[#00D6A0] bg-[#00D6A0]/10 border-[#00D6A0]/30",
    emerald: "text-[#00D6A0] bg-[#00D6A0]/10 border-[#00D6A0]/30",
    sky: "text-[#00D9F5] bg-[#00D9F5]/10 border-[#00D9F5]/30",
    amber: "text-[#FFB020] bg-[#FFB020]/10 border-[#FFB020]/30",
    warning: "text-[#FFB020] bg-[#FFB020]/10 border-[#FFB020]/30",
    rose: "text-[#FF4057] bg-[#FF4057]/10 border-[#FF4057]/35",
    critical: "text-[#FF4057] bg-[#FF4057]/10 border-[#FF4057]/35",
    indigo: "text-[#00D9F5] bg-[#00D9F5]/10 border-[#00D9F5]/30",
  }[accent] || "text-[#00D9F5] bg-[#00D9F5]/10 border-[#00D9F5]/30";

  const borderHover = {
    rose: "hover:border-[#FF4057]/50",
    critical: "hover:border-[#FF4057]/50",
    amber: "hover:border-[#FFB020]/50",
    warning: "hover:border-[#FFB020]/50",
    teal: "hover:border-[#00D6A0]/45",
    emerald: "hover:border-[#00D6A0]/45",
  }[accent] || "hover:border-[#00D9F5]/45";

  return (
    <div className={`dg-card p-4 flex items-start justify-between gap-3 transition ${borderHover}`}>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] truncate">
            {title}
          </p>
          {badge}
        </div>
        <p className="mt-1.5 text-2xl font-bold text-[#E8F0FA] font-mono tabular-nums tracking-tight truncate">
          {value}
        </p>
        {subtitle && (
          <p className="mt-1 text-xs text-[#91A1B7] leading-snug truncate" title={subtitle}>
            {subtitle}
          </p>
        )}
      </div>
      {Icon && (
        <div className={`p-2.5 rounded-lg border shrink-0 ${accents}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  );
}
