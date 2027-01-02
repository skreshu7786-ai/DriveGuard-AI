import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  Bell,
  Navigation,
  RefreshCw,
  ShieldCheck,
  Wand2,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import MedicalCard from "../components/MedicalCard";
import StatusBadge from "../components/StatusBadge";
import EmergencyMap from "../components/EmergencyMap";
import IncidentTimeline from "../components/IncidentTimeline";

const WORKFLOW_STATES = [
  "detected",
  "verification_required",
  "confirmed",
  "dispatched",
  "responding",
  "arrived",
  "resolved",
  "false_alarm",
];

export default function IncidentDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { notify } = useToast();

  const [incident, setIncident] = useState(null);
  const [hospitals, setHospitals] = useState([]);
  const [ambulances, setAmbulances] = useState([]);
  const [police, setPolice] = useState([]);
  const [loading, setLoading] = useState(true);

  const [nextStatus, setNextStatus] = useState("");
  const [statusReason, setStatusReason] = useState("");
  const [sevLevel, setSevLevel] = useState("medium");
  const [sevReason, setSevReason] = useState("");
  const [overrideForm, setOverrideForm] = useState({ hospital_id: "", ambulance_id: "", police_id: "", reason: "" });
  const [cancelReason, setCancelReason] = useState("");
  const [weightType, setWeightType] = useState("travel_time_min");

  const isStaff = user?.role === "admin" || user?.role === "responder";

  const loadIncident = useCallback(async () => {
    try {
      const [incRes, hRes, aRes, pRes] = await Promise.all([
        api.get(`/api/accidents/${id}`),
        api.get("/api/resources/hospitals"),
        api.get("/api/resources/ambulances"),
        api.get("/api/resources/police"),
      ]);
      const data = incRes.data;
      setIncident(data);
      setNextStatus(data.status);
      setSevLevel(data.severity_level);
      setOverrideForm({
        hospital_id: data.selected_hospital_id ? String(data.selected_hospital_id) : "",
        ambulance_id: data.selected_ambulance_id ? String(data.selected_ambulance_id) : "",
        police_id: data.selected_police_id ? String(data.selected_police_id) : "",
        reason: "",
      });
      setHospitals(hRes.data || []);
      setAmbulances(aRes.data || []);
      setPolice(pRes.data || []);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load incident details"), "error");
    } finally {
      setLoading(false);
    }
  }, [id, notify]);

  useEffect(() => {
    loadIncident();
  }, [loadIncident]);

  const handleStatusUpdate = async (e) => {
    e.preventDefault();
    try {
      await api.patch(`/api/accidents/${id}/status`, { status: nextStatus, reason: statusReason || undefined });
      setStatusReason("");
      notify(`Incident status updated to ${nextStatus}`, "success");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to update status"), "error");
    }
  };

  const handleSeverityReview = async (e) => {
    e.preventDefault();
    try {
      await api.put(`/api/severity/${id}/review`, { severity_level: sevLevel, reason: sevReason });
      setSevReason("");
      notify("Preliminary severity review saved", "success");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Severity review failed"), "error");
    }
  };

  const handleAutoSelect = async () => {
    try {
      await api.post(`/api/resources/accidents/${id}/auto-select`);
      notify("Optimal available emergency resources auto-selected", "success");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Auto-selection failed"), "error");
    }
  };

  const handleOverride = async (e) => {
    e.preventDefault();
    try {
      await api.post(`/api/resources/accidents/${id}/override`, {
        hospital_id: overrideForm.hospital_id ? Number(overrideForm.hospital_id) : null,
        ambulance_id: overrideForm.ambulance_id ? Number(overrideForm.ambulance_id) : null,
        police_id: overrideForm.police_id ? Number(overrideForm.police_id) : null,
        reason: overrideForm.reason,
      });
      notify("Resource override recorded", "success");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Override rejected (check resource availability)"), "error");
    }
  };

  const handleComputeRoute = async (resourceType) => {
    try {
      await api.post("/api/routing/compute", {
        accident_id: Number(id),
        resource_type: resourceType,
        edge_weight_type: weightType,
        prefer_osrm: false,
      });
      notify(`Computed Dijkstra ${resourceType} route (${weightType})`, "success");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Route computation failed"), "error");
    }
  };

  const handleCancelFalseAlarm = async (e) => {
    e.preventDefault();
    try {
      const res = await api.post(`/api/accidents/${id}/cancel-false-alarm`, { reason: cancelReason });
      setCancelReason("");
      notify(`Cancelled as false alarm (${res.data.cancelled_notifications} alerts cancelled)`, "info");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Cancellation failed"), "error");
    }
  };

  const handleResendAlerts = async () => {
    try {
      await api.post(`/api/notifications/accidents/${id}/dispatch`);
      notify("Emergency alert dispatch triggered", "success");
      loadIncident();
    } catch (err) {
      notify(getErrorMessage(err, "Alert dispatch failed"), "error");
    }
  };

  if (loading) return <div className="p-8 text-center text-sm font-mono text-[#91A1B7]">Loading incident…</div>;
  if (!incident) return <div className="p-8 text-center text-sm text-[#FF4057]">Incident not found.</div>;

  const backTo = isStaff ? "/emergencies" : "/accidents";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <Link to={backTo} className="inline-flex items-center gap-1 text-xs font-mono text-[#00D9F5] hover:underline">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to queue
          </Link>
          <h2 className="text-xl font-mono font-bold text-[#E8F0FA] flex flex-wrap items-center gap-2">
            {incident.incident_code}
            <StatusBadge value={incident.status} />
            <StatusBadge value={incident.severity_level} label={`${incident.severity_level} (${incident.severity_score}/100)`} />
            {incident.is_simulated && <StatusBadge value="simulated" />}
          </h2>
        </div>
        <button type="button" onClick={loadIncident} className="btn-secondary text-xs py-1.5">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh
        </button>
      </div>

      {/* Preliminary Triage Disclaimer */}
      <div className="p-3.5 rounded-xl bg-[#FFB020]/10 border border-[#FFB020]/40 text-[#FFB020] text-xs flex items-start gap-2.5">
        <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
        <p>{incident.severity_explanation?.disclaimer || "Preliminary triage only — not a medical diagnosis."}</p>
      </div>

      {/* Map + Severity Factors */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 dg-card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#E8F0FA]">Incident Location & Optimized Routes</h3>
            <div className="flex flex-wrap items-center gap-2">
              <select className="input-field py-1 text-xs w-auto" value={weightType} onChange={(e) => setWeightType(e.target.value)}>
                <option value="travel_time_min">Weight: Travel Time</option>
                <option value="distance_km">Weight: Distance (km)</option>
              </select>
              <button type="button" onClick={() => handleComputeRoute("ambulance")} className="btn-secondary text-xs py-1">
                <Navigation className="w-3.5 h-3.5" /> Ambulance Route
              </button>
              <button type="button" onClick={() => handleComputeRoute("hospital")} className="btn-secondary text-xs py-1">
                <Navigation className="w-3.5 h-3.5" /> Hospital Route
              </button>
            </div>
          </div>
          <EmergencyMap
            center={[incident.latitude, incident.longitude]}
            zoom={13}
            height="340px"
            accidents={[incident]}
            hospitals={incident.selected_hospital ? [incident.selected_hospital] : []}
            ambulances={incident.selected_ambulance ? [incident.selected_ambulance] : []}
            policeStations={incident.selected_police ? [incident.selected_police] : []}
            routes={incident.routes || []}
          />
          {incident.routes?.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              {incident.routes.slice(0, 2).map((r) => (
                <div key={r.id} className="dg-inset p-2.5 space-y-0.5">
                  <p className="font-mono font-semibold text-[#00D9F5] uppercase">
                    {r.resource_type} • {r.routing_engine}
                  </p>
                  <p className="text-[#E8F0FA] font-mono tabular-nums">
                    {r.distance_km} km • Est. {r.estimated_time_min} min (non-live traffic)
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Explainable Preliminary Severity</h3>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="dg-inset p-2.5">
              <p className="text-[#91A1B7]">Peak Accel</p>
              <p className="font-mono font-semibold text-[#FF4057] tabular-nums">{incident.peak_accel_g} g</p>
            </div>
            <div className="dg-inset p-2.5">
              <p className="text-[#91A1B7]">Peak Gyro</p>
              <p className="font-mono font-semibold text-[#FFB020] tabular-nums">{incident.peak_gyro_dps} dps</p>
            </div>
            <div className="dg-inset p-2.5">
              <p className="text-[#91A1B7]">Fusion Confidence</p>
              <p className="font-mono font-semibold text-[#00D9F5] tabular-nums">{(incident.accident_confidence * 100).toFixed(1)}%</p>
            </div>
            <div className="dg-inset p-2.5">
              <p className="text-[#91A1B7]">Injuries Reported</p>
              <p className="font-mono font-semibold text-[#E8F0FA] tabular-nums">{incident.reported_injuries}</p>
            </div>
          </div>
          <ul className="space-y-1.5 text-xs">
            {(incident.severity_explanation?.factors || []).map((f, i) => (
              <li key={i} className="dg-inset p-2 flex items-start justify-between gap-2">
                <span className="text-[#E8F0FA]">{f.reason}</span>
                <span className="text-[#00D9F5] font-mono font-semibold shrink-0">+{f.points}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Staff Actions */}
      {isStaff && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <form onSubmit={handleStatusUpdate} className="dg-card p-4 space-y-3 text-xs">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#00D9F5]" /> Update Incident Workflow
            </h3>
            <select className="input-field" value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
              {WORKFLOW_STATES.map((st) => (
                <option key={st} value={st}>{st.replace(/_/g, " ")}</option>
              ))}
            </select>
            <input placeholder="Transition notes / reason" className="input-field" value={statusReason} onChange={(e) => setStatusReason(e.target.value)} />
            <button type="submit" className="btn-primary w-full text-xs">Save Workflow Status</button>

            <div className="pt-3 border-t border-[#1D2B3D] space-y-2">
              <button type="button" onClick={handleResendAlerts} className="btn-secondary w-full text-xs">
                <Bell className="w-3.5 h-3.5" /> Re-Dispatch Emergency Alerts
              </button>
            </div>
          </form>

          <form onSubmit={handleOverride} className="dg-card p-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-[#E8F0FA]">Emergency Resources</h3>
              <button type="button" onClick={handleAutoSelect} className="btn-teal text-[11px] py-1 px-2">
                <Wand2 className="w-3 h-3" /> Auto-Select
              </button>
            </div>
            <select className="input-field" value={overrideForm.hospital_id} onChange={(e) => setOverrideForm((s) => ({ ...s, hospital_id: e.target.value }))}>
              <option value="">— Select Hospital —</option>
              {hospitals.map((h) => (
                <option key={h.id} value={h.id} disabled={h.status === "unavailable" || h.available_beds === 0}>
                  {h.name} ({h.status}, {h.available_beds} beds)
                </option>
              ))}
            </select>
            <select className="input-field" value={overrideForm.ambulance_id} onChange={(e) => setOverrideForm((s) => ({ ...s, ambulance_id: e.target.value }))}>
              <option value="">— Select Ambulance —</option>
              {ambulances.map((a) => (
                <option key={a.id} value={a.id} disabled={["maintenance", "unavailable"].includes(a.status)}>
                  {a.call_sign} ({a.ambulance_type}, {a.status})
                </option>
              ))}
            </select>
            <select className="input-field" value={overrideForm.police_id} onChange={(e) => setOverrideForm((s) => ({ ...s, police_id: e.target.value }))}>
              <option value="">— Select Police —</option>
              {police.map((p) => (
                <option key={p.id} value={p.id} disabled={p.status === "unavailable" || p.units_available === 0}>
                  {p.name} ({p.units_available} units)
                </option>
              ))}
            </select>
            <input required minLength={3} placeholder="Override reason (required)" className="input-field" value={overrideForm.reason} onChange={(e) => setOverrideForm((s) => ({ ...s, reason: e.target.value }))} />
            <button type="submit" className="btn-primary w-full text-xs">Record Resource Override</button>
          </form>

          <div className="dg-card p-4 space-y-4 text-xs">
            <form onSubmit={handleSeverityReview} className="space-y-2.5">
              <h3 className="text-sm font-semibold text-[#E8F0FA]">Responder Severity Review</h3>
              <select className="input-field" value={sevLevel} onChange={(e) => setSevLevel(e.target.value)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
              <input required minLength={3} placeholder="Clinical / scene triage reason" className="input-field" value={sevReason} onChange={(e) => setSevReason(e.target.value)} />
              <button type="submit" className="btn-secondary w-full text-xs">Update Severity</button>
            </form>

            <form onSubmit={handleCancelFalseAlarm} className="pt-3 border-t border-[#1D2B3D] space-y-2">
              <h4 className="font-semibold text-[#FF4057] flex items-center gap-1.5">
                <Ban className="w-3.5 h-3.5" /> Cancel as False Alarm
              </h4>
              <input required minLength={3} placeholder="Cancellation reason…" className="input-field" value={cancelReason} onChange={(e) => setCancelReason(e.target.value)} />
              <button type="submit" className="btn-danger w-full text-xs">Cancel Incident & Pending Alerts</button>
            </form>
          </div>
        </div>
      )}

      <MedicalCard accidentId={id} />

      {/* Notifications & Response Timeline */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Notification Delivery Log</h3>
          <ul className="space-y-2 text-xs max-h-72 overflow-y-auto pr-1">
            {(incident.notifications || []).map((n) => (
              <li key={n.id} className="dg-inset p-2.5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold uppercase text-[#00D9F5]">{n.channel}</span>
                  <StatusBadge value={n.status} />
                </div>
                <p className="text-[#91A1B7] truncate">{n.recipient_contact || "broadcast"}</p>
                {n.error_message && <p className="text-[#FFB020] text-[11px]">{n.error_message}</p>}
              </li>
            ))}
          </ul>
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Response Audit Timeline</h3>
          <div className="max-h-72 overflow-y-auto pr-1">
            <IncidentTimeline history={incident.history || []} />
          </div>
        </div>
      </div>
    </div>
  );
}
