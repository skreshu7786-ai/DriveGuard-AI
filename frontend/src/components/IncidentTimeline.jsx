import StatusBadge from "./StatusBadge";

export default function IncidentTimeline({ history = [] }) {
  if (!history.length) {
    return <p className="text-xs text-[#91A1B7]">No response history logged yet.</p>;
  }
  return (
    <ol className="relative border-l border-[#1D2B3D] ml-2 space-y-4">
      {history.map((h) => (
        <li key={h.id} className="pl-5 relative">
          <span className="absolute -left-[5px] top-1.5 w-2.5 h-2.5 rounded-full bg-[#00D9F5] ring-4 ring-[#101927]" />
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-semibold text-[#E8F0FA] uppercase tracking-wide">
              {h.action.replace(/_/g, " ")}
            </span>
            {h.to_status && <StatusBadge value={h.to_status} />}
            <span className="text-[#91A1B7] font-mono text-[10px]">
              {new Date(h.created_at).toLocaleString()}
            </span>
            {h.actor_role && (
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#0B1220] border border-[#1D2B3D] text-[#00D9F5] uppercase font-mono">
                {h.actor_role}
              </span>
            )}
          </div>
          {h.reason && <p className="text-xs text-[#91A1B7] mt-1">{h.reason}</p>}
        </li>
      ))}
    </ol>
  );
}
