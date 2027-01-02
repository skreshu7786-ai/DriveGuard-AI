import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  ExternalLink,
  MapPin,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import StatusBadge from "../components/StatusBadge";
import EmergencyMap from "../components/EmergencyMap";
import Modal from "../components/Modal";

export default function AccidentDetectionPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const { lastEvent } = useWebSocket();
  const isStaff = user?.role === "admin" || user?.role === "responder";

  const [accidents, setAccidents] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [severityFilter, setSeverityFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  const [falseAlarmModal, setFalseAlarmModal] = useState(null);
  const [cancelReason, setCancelReason] = useState("");

  const loadAccidents = useCallback(async () => {
    try {
      const params = {};
      if (severityFilter) params.severity = severityFilter;
      if (statusFilter) params.status = statusFilter;
      const res = await api.get("/api/accidents", { params });
      const list = res.data || [];
      setAccidents(list);
      setSelectedId((prev) => (prev && list.some((a) => a.id === prev) ? prev : list[0]?.id ?? null));
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load accident events"), "error");
    } finally {
      setLoading(false);
    }
  }, [severityFilter, statusFilter, notify]);

  useEffect(() => {
    loadAccidents();
  }, [loadAccidents]);

  useEffect(() => {
    if (
      lastEvent?.event &&
      ["accident_alert", "accident_updated", "accident_cancelled", "simulation_completed"].includes(
        lastEvent.event
      )
    ) {
      loadAccidents();
    }
  }, [lastEvent?.receivedAt, loadAccidents]);

  const selected = useMemo(
    () => accidents.find((a) => a.id === selectedId) || null,
    [accidents, selectedId]
  );

  const activeCritical = accidents.filter(
    (a) => a.severity_level === "high" && !["resolved", "false_alarm"].includes(a.status)
  );

  const handleVerify = async (acc) => {
    setBusyId(acc.id);
    try {
      await api.post(`/api/accidents/${acc.id}/acknowledge`);
      notify(`Incident ${acc.incident_code} verified/confirmed`, "success");
      loadAccidents();
    } catch (err) {
      notify(getErrorMessage(err, "Verification failed"), "error");
    } finally {
      setBusyId(null);
    }
  };

  const handleFalseAlarmSubmit = async (e) => {
    e.preventDefault();
    if (!falseAlarmModal) return;
    setBusyId(falseAlarmModal.id);
    try {
      await api.post(`/api/accidents/${falseAlarmModal.id}/cancel-false-alarm`, {
        reason: cancelReason,
      });
      notify(`Marked ${falseAlarmModal.incident_code} as false alarm`, "info");
      setFalseAlarmModal(null);
      setCancelReason("");
      loadAccidents();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to cancel false alarm"), "error");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Accident Detection & Fusion</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Multimodal sensor + vision accident evidence, detection confidence, severity triage & verification controls
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            className="input-field py-1.5 w-auto text-xs"
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
          >
            <option value="">All Severities</option>
            <option value="high">High (Critical)</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            className="input-field py-1.5 w-auto text-xs"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            <option value="detected">Detected</option>
            <option value="verification_required">Verification Required</option>
            <option value="confirmed">Confirmed</option>
            <option value="dispatched">Dispatched</option>
            <option value="resolved">Resolved</option>
            <option value="false_alarm">False Alarm</option>
          </select>
          <button type="button" onClick={loadAccidents} className="btn-secondary text-xs py-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {/* Status Banner */}
      {activeCritical.length > 0 ? (
        <div className="dg-card dg-card-critical p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-[#FF4057]/20 text-[#FF4057]">
              <ShieldAlert className="w-6 h-6 animate-pulse" />
            </div>
            <div>
              <p className="text-xs font-mono font-bold text-[#FF4057] uppercase tracking-wider">
                CRITICAL ACCIDENT ALERT — {activeCritical.length} Active High-Severity Event{activeCritical.length > 1 ? "s" : ""}
              </p>
              <p className="text-xs text-[#E8F0FA] mt-0.5">
                Latest: {activeCritical[0].incident_code} ({activeCritical[0].vehicle_plate || "Vehicle"}) •{" "}
                Peak {activeCritical[0].peak_accel_g}g • Confidence {Math.round(activeCritical[0].accident_confidence * 100)}%
              </p>
            </div>
          </div>
          <Link to={`/incidents/${activeCritical[0].id}`} className="btn-danger text-xs">
            Open Incident Response <ExternalLink className="w-3.5 h-3.5" />
          </Link>
        </div>
      ) : (
        <div className="dg-card p-3.5 border-[#00D6A0]/35 flex items-center gap-3 text-xs">
          <CheckCircle2 className="w-5 h-5 text-[#00D6A0] shrink-0" />
          <div>
            <p className="font-mono font-semibold text-[#00D6A0] uppercase tracking-wider">
              No Active High-Severity Accidents
            </p>
            <p className="text-[#91A1B7]">
              Multi-sample time-window filtering is active to reject single-spike pothole false alarms.
            </p>
          </div>
        </div>
      )}

      {/* Main Split: History Table + Evidence Panel */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-7 dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA]">Event History ({accidents.length})</h3>
            <span className="text-[10px] font-mono text-[#91A1B7]">Select a row to inspect sensor evidence</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
                <tr>
                  <th className="py-2 pr-2">Code</th>
                  <th className="py-2 pr-2">Vehicle</th>
                  <th className="py-2 pr-2">Confidence</th>
                  <th className="py-2 pr-2">Severity</th>
                  <th className="py-2 pr-2">Status</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1D2B3D]/60">
                {loading ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-[#91A1B7]">Loading events…</td>
                  </tr>
                ) : (
                  accidents.map((a) => {
                    const active = a.id === selectedId;
                    const isHigh = a.severity_level === "high" && !["resolved", "false_alarm"].includes(a.status);
                    return (
                      <tr
                        key={a.id}
                        onClick={() => setSelectedId(a.id)}
                        className={`cursor-pointer transition ${
                          active
                            ? "bg-[#00D9F5]/10"
                            : isHigh
                            ? "bg-[#FF4057]/5 hover:bg-[#FF4057]/10"
                            : "hover:bg-[#131F31]/70"
                        }`}
                      >
                        <td className="py-2.5 pr-2 font-mono font-semibold text-[#00D9F5] whitespace-nowrap">
                          {a.incident_code}
                          {a.is_simulated && (
                            <span className="ml-1.5 text-[9px] px-1 py-0.5 rounded bg-[#00D9F5]/15 text-[#00D9F5]">
                              SIM
                            </span>
                          )}
                        </td>
                        <td className="py-2.5 pr-2 text-[#E8F0FA] whitespace-nowrap">
                          {a.vehicle_plate || `#${a.vehicle_id}`}
                        </td>
                        <td className="py-2.5 pr-2 font-mono tabular-nums text-[#E8F0FA]">
                          {Math.round(a.accident_confidence * 100)}%
                        </td>
                        <td className="py-2.5 pr-2"><StatusBadge value={a.severity_level} /></td>
                        <td className="py-2.5 pr-2"><StatusBadge value={a.status} /></td>
                        <td className="py-2.5 font-mono text-[11px] text-[#91A1B7] whitespace-nowrap">
                          {new Date(a.detected_at).toLocaleString()}
                        </td>
                      </tr>
                    );
                  })
                )}
                {!loading && !accidents.length && (
                  <tr>
                    <td colSpan={6} className="py-8 text-center text-[#91A1B7]">
                      No accident events match the selected filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Selected Incident Evidence Inspector */}
        <div className="xl:col-span-5 space-y-4">
          {selected ? (
            <div className={`dg-card p-4 space-y-4 ${selected.severity_level === "high" && !["resolved", "false_alarm"].includes(selected.status) ? "dg-card-critical" : ""}`}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-mono font-bold text-[#E8F0FA]">{selected.incident_code}</h3>
                    {selected.is_simulated && <StatusBadge value="simulated" />}
                  </div>
                  <p className="text-xs text-[#91A1B7] mt-0.5">
                    {selected.vehicle_plate || "Unknown plate"} •{" "}
                    <span className="font-mono">{selected.esp32_device_id || "ESP32"}</span>
                    {selected.driver_name ? ` • ${selected.driver_name}` : ""}
                  </p>
                </div>
                <StatusBadge value={selected.severity_level} label={`${selected.severity_level} (${selected.severity_score})`} />
              </div>

              {/* Confidence bar */}
              <div className="space-y-1">
                <div className="flex justify-between text-[11px] font-mono">
                  <span className="text-[#91A1B7]">DETECTION CONFIDENCE</span>
                  <span className="text-[#E8F0FA] font-bold">
                    {(selected.accident_confidence * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="h-2.5 rounded-full bg-[#070B12] border border-[#1D2B3D] overflow-hidden">
                  <div
                    className={`h-full ${
                      selected.accident_confidence >= 0.75
                        ? "bg-[#FF4057]"
                        : selected.accident_confidence >= 0.5
                        ? "bg-[#FFB020]"
                        : "bg-[#00D6A0]"
                    }`}
                    style={{ width: `${Math.min(100, Math.round(selected.accident_confidence * 100))}%` }}
                  />
                </div>
              </div>

              {/* Sensor Evidence */}
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="dg-inset p-2.5">
                  <p className="text-[10px] font-mono text-[#91A1B7]">PEAK ACCEL</p>
                  <p className="text-sm font-mono font-bold text-[#FF4057] tabular-nums">{selected.peak_accel_g} g</p>
                </div>
                <div className="dg-inset p-2.5">
                  <p className="text-[10px] font-mono text-[#91A1B7]">PEAK GYRO</p>
                  <p className="text-sm font-mono font-bold text-[#FFB020] tabular-nums">{selected.peak_gyro_dps} dps</p>
                </div>
                <div className="dg-inset p-2.5">
                  <p className="text-[10px] font-mono text-[#91A1B7]">IMPACT SPD</p>
                  <p className="text-sm font-mono font-bold text-[#00D9F5] tabular-nums">
                    {selected.speed_at_impact_kmh ?? 0} km/h
                  </p>
                </div>
                <div className="dg-inset p-2.5">
                  <p className="text-[10px] font-mono text-[#91A1B7]">SENSOR SCORE</p>
                  <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">{selected.sensor_score}</p>
                </div>
                <div className="dg-inset p-2.5">
                  <p className="text-[10px] font-mono text-[#91A1B7]">VISION SCORE</p>
                  <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">{selected.vision_score}</p>
                </div>
                <div className="dg-inset p-2.5">
                  <p className="text-[10px] font-mono text-[#91A1B7]">STATUS</p>
                  <div className="mt-0.5"><StatusBadge value={selected.status} /></div>
                </div>
              </div>

              {/* GPS Mini Map */}
              <div className="space-y-1.5">
                <p className="text-[11px] font-mono text-[#91A1B7] flex items-center gap-1.5">
                  <MapPin className="w-3.5 h-3.5 text-[#00D9F5]" />
                  GPS: {selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)}
                </p>
                <EmergencyMap
                  center={[selected.latitude, selected.longitude]}
                  zoom={13}
                  height="210px"
                  accidents={[selected]}
                />
              </div>

              {/* Verification Controls */}
              <div className="flex flex-wrap gap-2 pt-2 border-t border-[#1D2B3D]">
                {isStaff && !["resolved", "false_alarm"].includes(selected.status) && (
                  <>
                    <button
                      type="button"
                      disabled={busyId === selected.id}
                      onClick={() => handleVerify(selected)}
                      className="btn-teal text-xs flex-1"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Verify / Confirm
                    </button>
                    <button
                      type="button"
                      disabled={busyId === selected.id}
                      onClick={() => setFalseAlarmModal(selected)}
                      className="btn-danger text-xs flex-1"
                    >
                      <Ban className="w-3.5 h-3.5" /> False Alarm
                    </button>
                  </>
                )}
                <Link to={`/incidents/${selected.id}`} className="btn-secondary text-xs w-full">
                  <ExternalLink className="w-3.5 h-3.5" /> Open Full Incident & Dispatch Console
                </Link>
              </div>
            </div>
          ) : (
            <div className="dg-card p-8 text-center text-xs text-[#91A1B7]">
              <AlertTriangle className="w-8 h-8 mx-auto mb-2 opacity-50" />
              Select an accident event to inspect evidence.
            </div>
          )}
        </div>
      </div>

      <Modal
        open={Boolean(falseAlarmModal)}
        title={`Mark ${falseAlarmModal?.incident_code || ""} as False Alarm`}
        subtitle="Cancels pending emergency notifications and writes an audit history entry."
        onClose={() => {
          setFalseAlarmModal(null);
          setCancelReason("");
        }}
      >
        <form onSubmit={handleFalseAlarmSubmit} className="space-y-4 text-xs">
          <div>
            <label className="block text-[#91A1B7] mb-1">Verification Reason (required)</label>
            <textarea
              required
              minLength={3}
              rows={3}
              className="input-field"
              placeholder="e.g., Confirmed pothole impact via driver check-in call."
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setFalseAlarmModal(null);
                setCancelReason("");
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
