import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Ban,
  CheckCheck,
  CheckCircle2,
  ExternalLink,
  MapPin,
  Phone,
  RefreshCw,
  ShieldAlert,
  Siren,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import MetricCard from "../components/MetricCard";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";

export default function EmergencyManagementPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const { lastEvent } = useWebSocket();
  const isStaff = user?.role === "admin" || user?.role === "responder";

  const [accidents, setAccidents] = useState([]);
  const [filter, setFilter] = useState("active");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);
  const [falseAlarmTarget, setFalseAlarmTarget] = useState(null);
  const [falseAlarmReason, setFalseAlarmReason] = useState("");

  const loadData = useCallback(async () => {
    try {
      const res = await api.get("/api/accidents");
      setAccidents(res.data || []);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load emergencies"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (
      lastEvent?.event &&
      ["accident_alert", "accident_updated", "accident_cancelled", "simulation_completed"].includes(
        lastEvent.event
      )
    ) {
      loadData();
    }
  }, [lastEvent?.receivedAt, loadData]);

  const activeList = accidents.filter((a) => !["resolved", "false_alarm"].includes(a.status));
  const pendingCount = activeList.filter((a) =>
    ["detected", "verification_required"].includes(a.status)
  ).length;
  const highCount = activeList.filter((a) => a.severity_level === "high").length;
  const closedCount = accidents.filter((a) => ["resolved", "false_alarm"].includes(a.status)).length;

  const displayed =
    filter === "active"
      ? activeList
      : filter === "high"
      ? activeList.filter((a) => a.severity_level === "high")
      : filter === "closed"
      ? accidents.filter((a) => ["resolved", "false_alarm"].includes(a.status))
      : accidents;

  const handleAcknowledge = async (acc) => {
    setBusyId(acc.id);
    try {
      await api.post(`/api/accidents/${acc.id}/acknowledge`);
      notify(`Acknowledged emergency ${acc.incident_code}`, "success");
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to acknowledge emergency"), "error");
    } finally {
      setBusyId(null);
    }
  };

  const handleResolve = async (acc) => {
    setBusyId(acc.id);
    try {
      await api.patch(`/api/accidents/${acc.id}/status`, {
        status: "resolved",
        reason: `Resolved via Emergency Management Console by ${user?.full_name || "responder"}`,
      });
      notify(`Resolved ${acc.incident_code}`, "success");
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to resolve emergency"), "error");
    } finally {
      setBusyId(null);
    }
  };

  const handleConfirmFalseAlarm = async (e) => {
    e.preventDefault();
    if (!falseAlarmTarget) return;
    setBusyId(falseAlarmTarget.id);
    try {
      const res = await api.post(`/api/accidents/${falseAlarmTarget.id}/cancel-false-alarm`, {
        reason: falseAlarmReason,
      });
      notify(
        `False alarm recorded (${res.data.cancelled_notifications} notifications cancelled)`,
        "info"
      );
      setFalseAlarmTarget(null);
      setFalseAlarmReason("");
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to mark false alarm"), "error");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight flex items-center gap-2">
            <Siren className="w-5 h-5 text-[#FF4057]" /> Emergency Management Center
          </h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Live SOS incident queue with real backend Acknowledge, Resolve & False Alarm dispatch controls
          </p>
        </div>
        <button type="button" onClick={loadData} className="btn-secondary text-xs py-1.5">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh Queue
        </button>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Active SOS"
          value={activeList.length}
          subtitle="Open emergency events"
          icon={Siren}
          accent={activeList.length > 0 ? "critical" : "teal"}
        />
        <MetricCard
          title="Pending Verification"
          value={pendingCount}
          subtitle="Needs responder acknowledgement"
          icon={AlertTriangle}
          accent={pendingCount > 0 ? "warning" : "teal"}
        />
        <MetricCard
          title="High Severity"
          value={highCount}
          subtitle="Active critical triage cases"
          icon={ShieldAlert}
          accent={highCount > 0 ? "critical" : "cyan"}
        />
        <MetricCard
          title="Resolved / False Alarm"
          value={closedCount}
          subtitle={`Out of ${accidents.length} total incidents`}
          icon={CheckCircle2}
          accent="teal"
        />
      </div>

      {/* Filter Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: "active", label: `Active (${activeList.length})` },
          { id: "high", label: `High Severity (${highCount})` },
          { id: "closed", label: `Closed (${closedCount})` },
          { id: "all", label: `All (${accidents.length})` },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setFilter(t.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-mono border transition ${
              filter === t.id
                ? "bg-[#00D9F5]/15 border-[#00D9F5]/50 text-[#00D9F5] font-semibold"
                : "bg-[#101927] border-[#1D2B3D] text-[#91A1B7] hover:text-[#E8F0FA]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Emergency Cards */}
      {loading ? (
        <div className="dg-card p-10 text-center text-xs font-mono text-[#91A1B7]">
          Loading emergency queue…
        </div>
      ) : displayed.length === 0 ? (
        <div className="dg-card p-10 text-center space-y-2">
          <CheckCircle2 className="w-8 h-8 mx-auto text-[#00D6A0]" />
          <p className="text-sm font-semibold text-[#E8F0FA]">No emergencies in this queue</p>
          <p className="text-xs text-[#91A1B7]">All filtered incidents are clear.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {displayed.map((a) => {
            const isClosed = ["resolved", "false_alarm"].includes(a.status);
            const isHigh = a.severity_level === "high" && !isClosed;
            return (
              <div
                key={a.id}
                className={`dg-card p-4 space-y-3 ${isHigh ? "dg-card-critical" : ""}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="px-1.5 py-0.5 rounded bg-[#FF4057]/15 border border-[#FF4057]/40 text-[#FF4057] text-[10px] font-mono font-bold">
                        SOS
                      </span>
                      <Link
                        to={`/incidents/${a.id}`}
                        className="text-sm font-mono font-bold text-[#00D9F5] hover:underline"
                      >
                        {a.incident_code}
                      </Link>
                      {a.is_simulated && <StatusBadge value="simulated" />}
                    </div>
                    <p className="text-[11px] font-mono text-[#91A1B7] mt-1">
                      {new Date(a.detected_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge value={a.severity_level} label={`${a.severity_level} (${a.severity_score})`} />
                    <StatusBadge value={a.status} />
                  </div>
                </div>

                {/* Driver & Vehicle Info */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
                  <div className="dg-inset p-2.5 space-y-0.5">
                    <p className="text-[10px] font-mono uppercase text-[#91A1B7]">Driver</p>
                    <p className="font-semibold text-[#E8F0FA]">{a.driver_name || "Unassigned driver"}</p>
                    <p className="text-[#91A1B7] flex items-center gap-1">
                      <Phone className="w-3 h-3 text-[#00D9F5]" />
                      {a.driver_phone || "No phone"} {a.driver_blood_group ? `• ${a.driver_blood_group}` : ""}
                    </p>
                  </div>
                  <div className="dg-inset p-2.5 space-y-0.5">
                    <p className="text-[10px] font-mono uppercase text-[#91A1B7]">Vehicle & GPS</p>
                    <p className="font-semibold text-[#E8F0FA]">
                      {a.vehicle_plate || `#${a.vehicle_id}`}{" "}
                      <span className="font-mono font-normal text-[#00D9F5] text-[11px]">
                        {a.esp32_device_id || ""}
                      </span>
                    </p>
                    <p className="font-mono text-[#91A1B7] flex items-center gap-1">
                      <MapPin className="w-3 h-3 text-[#00D6A0]" />
                      {a.latitude.toFixed(4)}, {a.longitude.toFixed(4)}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 text-[11px] font-mono text-[#91A1B7]">
                  <span>Peak Accel: <strong className="text-[#E8F0FA]">{a.peak_accel_g}g</strong></span>
                  <span>Peak Gyro: <strong className="text-[#E8F0FA]">{a.peak_gyro_dps} dps</strong></span>
                  <span>Confidence: <strong className="text-[#E8F0FA]">{Math.round(a.accident_confidence * 100)}%</strong></span>
                  {a.reported_injuries > 0 && (
                    <span className="text-[#FF4057] font-bold">Injuries: {a.reported_injuries}</span>
                  )}
                </div>

                {/* Action Buttons */}
                <div className="flex flex-wrap gap-2 pt-2 border-t border-[#1D2B3D]">
                  {isStaff && !isClosed && (
                    <>
                      <button
                        type="button"
                        disabled={busyId === a.id || a.status === "confirmed"}
                        onClick={() => handleAcknowledge(a)}
                        className="btn-primary text-xs py-1.5"
                      >
                        <CheckCheck className="w-3.5 h-3.5" /> Acknowledge
                      </button>
                      <button
                        type="button"
                        disabled={busyId === a.id}
                        onClick={() => handleResolve(a)}
                        className="btn-teal text-xs py-1.5"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                      </button>
                      <button
                        type="button"
                        disabled={busyId === a.id}
                        onClick={() => setFalseAlarmTarget(a)}
                        className="btn-danger text-xs py-1.5"
                      >
                        <Ban className="w-3.5 h-3.5" /> False Alarm
                      </button>
                    </>
                  )}
                  <Link to={`/incidents/${a.id}`} className="btn-secondary text-xs py-1.5 ml-auto">
                    <ExternalLink className="w-3.5 h-3.5" /> Details
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* False Alarm Modal */}
      <Modal
        open={Boolean(falseAlarmTarget)}
        title={`False Alarm — ${falseAlarmTarget?.incident_code || ""}`}
        subtitle="Provide a brief verification reason before cancelling pending alerts."
        onClose={() => {
          setFalseAlarmTarget(null);
          setFalseAlarmReason("");
        }}
      >
        <form onSubmit={handleConfirmFalseAlarm} className="space-y-4 text-xs">
          <div>
            <label className="block text-[#91A1B7] mb-1">Reason (required)</label>
            <textarea
              required
              minLength={3}
              rows={3}
              className="input-field"
              placeholder="e.g., Driver confirmed safe; minor bump triggered accelerometer."
              value={falseAlarmReason}
              onChange={(e) => setFalseAlarmReason(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setFalseAlarmTarget(null);
                setFalseAlarmReason("");
              }}
              className="btn-secondary text-xs"
            >
              Cancel
            </button>
            <button type="submit" disabled={busyId != null} className="btn-danger text-xs">
              Confirm False Alarm
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
