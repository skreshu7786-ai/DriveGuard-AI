import { useEffect } from "react";
import { X } from "lucide-react";

export default function Modal({ open, title, subtitle, onClose, maxWidth = "max-w-lg", children }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => {
      if (e.key === "Escape") onClose?.();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-[#070B12]/80 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose?.();
      }}
    >
      <div className={`w-full ${maxWidth} bg-[#101927] border border-[#1D2B3D] rounded-xl shadow-2xl overflow-hidden max-h-[90vh] flex flex-col`}>
        <div className="px-5 py-4 border-b border-[#1D2B3D] flex items-start justify-between gap-3 bg-[#0B1220]">
          <div className="min-w-0">
            <h3 className="text-sm font-semibold text-[#E8F0FA]">{title}</h3>
            {subtitle && <p className="text-xs text-[#91A1B7] mt-0.5">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg text-[#91A1B7] hover:text-[#E8F0FA] hover:bg-[#131F31] transition"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}
