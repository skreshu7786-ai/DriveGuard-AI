import { useCallback, useEffect, useState } from "react";
import { Bell, Check, RefreshCw, RotateCcw } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import StatusBadge from "../components/StatusBadge";

export default function NotificationsPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const [items, setItems] = useState([]);
  const [gateways, setGateways] = useState(null);
  const [channel, setChannel] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const isStaff = user?.role === "admin" || user?.role === "responder";

  const loadAll = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (channel) params.set("channel", channel);
      if (statusFilter) params.set("status", statusFilter);
      const [nRes, gRes] = await Promise.all([
        api.get(`/api/notifications?${params.toString()}`),
        api.get("/api/notifications/gateway-status"),
      ]);
      setItems(nRes.data || []);
      setGateways(gRes.data);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load notifications"), "error");
    }
  }, [channel, statusFilter, notify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const markRead = async (id) => {
    try {
      await api.post(`/api/notifications/${id}/read`);
      loadAll();
    } catch (err) {
      notify(getErrorMessage(err, "Could not mark as read"), "error");
    }
  };

  const retrySend = async (id) => {
    try {
      const res = await api.post(`/api/notifications/${id}/retry`);
      notify(`Retry result: ${res.data.status}`, res.data.status === "sent" ? "success" : "warning");
      loadAll();
    } catch (err) {
      notify(getErrorMessage(err, "Retry failed"), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Emergency Notifications & Gateways</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Real-time WebSocket, persisted in-app alerts, SMTP email & SMS gateway status
          </p>
        </div>
        <button type="button" onClick={loadAll} className="btn-secondary text-xs py-1.5">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      {/* Honest Gateway Status */}
      {gateways && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          {Object.entries(gateways).map(([key, cfg]) => (
            <div key={key} className="dg-card p-3.5 flex items-center justify-between gap-2">
              <div>
                <p className="font-mono font-semibold uppercase text-[#E8F0FA]">{key.replace(/_/g, " ")}</p>
                <p className="text-[#91A1B7] text-[11px]">{cfg.mode || cfg.provider || cfg.host || "No credentials"}</p>
              </div>
              <StatusBadge value={cfg.configured ? "available" : "unconfigured"} label={cfg.configured ? "READY" : "UNCONFIGURED"} />
            </div>
          ))}
        </div>
      )}

      {/* Filter & Table */}
      <div className="dg-card p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
            <Bell className="w-4 h-4 text-[#00D9F5]" /> Notification History ({items.length})
          </h3>
          <div className="flex gap-2">
            <select className="input-field py-1.5 text-xs w-auto" value={channel} onChange={(e) => setChannel(e.target.value)}>
              <option value="">All Channels</option>
              <option value="websocket">WebSocket</option>
              <option value="in_app">In-App</option>
              <option value="email">Email (SMTP)</option>
              <option value="sms">SMS</option>
            </select>
            <select className="input-field py-1.5 text-xs w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All Statuses</option>
              <option value="delivered">Delivered</option>
              <option value="sent">Sent</option>
              <option value="unconfigured">Unconfigured</option>
              <option value="failed">Failed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-2 pr-3">Channel</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Subject</th>
                <th className="py-2 pr-3">Recipient</th>
                <th className="py-2 pr-3">Retries</th>
                <th className="py-2 pr-3">Note / Error</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {items.map((n) => (
                <tr key={n.id} className={n.is_read ? "opacity-70" : "hover:bg-[#131F31]/60"}>
                  <td className="py-2 pr-3 font-mono uppercase font-medium text-[#00D9F5]">{n.channel}</td>
                  <td className="py-2 pr-3"><StatusBadge value={n.status} /></td>
                  <td className="py-2 pr-3 max-w-xs truncate text-[#E8F0FA]">{n.subject}</td>
                  <td className="py-2 pr-3 text-[#91A1B7] max-w-[160px] truncate">{n.recipient_contact || "—"}</td>
                  <td className="py-2 pr-3 font-mono tabular-nums">{n.retry_count}/{n.max_retries}</td>
                  <td className="py-2 pr-3 text-[#FFB020] max-w-xs truncate">{n.error_message || n.cancellation_reason || "—"}</td>
                  <td className="py-2 flex items-center gap-1.5">
                    {!n.is_read && n.channel === "in_app" && (
                      <button type="button" onClick={() => markRead(n.id)} className="btn-secondary text-[10px] py-1 px-2">
                        <Check className="w-3 h-3" /> Read
                      </button>
                    )}
                    {isStaff && ["failed", "unconfigured"].includes(n.status) && n.retry_count < n.max_retries && (
                      <button type="button" onClick={() => retrySend(n.id)} className="btn-warning text-[10px] py-1 px-2">
                        <RotateCcw className="w-3 h-3" /> Retry
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {!items.length && (
                <tr><td colSpan={7} className="py-6 text-center text-[#91A1B7]">No notifications found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
