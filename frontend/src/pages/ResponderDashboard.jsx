import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Ambulance,
  Building2,
  CheckCircle2,
  RefreshCw,
  Search,
  ShieldAlert,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import MetricCard from "../components/MetricCard";
import StatusBadge from "../components/StatusBadge";
import EmergencyMap from "../components/EmergencyMap";

const STATUSES = [
  "",
  "detected",
  "verification_required",
  "confirmed",
  "dispatched",
  "responding",
  "arrived",
  "resolved",
  "false_alarm",
];

export default function ResponderDashboard() {
  const { notify } = useToast();
  const { lastEvent } = useWebSocket();

  const [accidents, setAccidents] = useState([]);
  const [hospitals, setHospitals] = useState([]);
  const [ambulances, setAmbulances] = useState([]);
  const [police, setPolice] = useState([]);
  const [routes, setRoutes] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);

  const loadAll = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (severityFilter) params.set("severity", severityFilter);
      const [aRes, hRes, ambRes, pRes] = await Promise.all([
        api.get(`/api/accidents?${params.toString()}`),
        api.get("/api/resources/hospitals"),
        api.get("/api/resources/ambulances"),
        api.get("/api/resources/police"),
      ]);
      const accList = aRes.data || [];
      setAccidents(accList);
      setHospitals(hRes.data || []);
      setAmbulances(ambRes.data || []);
      setPolice(pRes.data || []);

      const activeFirst = accList.find((a) => !["resolved", "false_alarm"].includes(a.status));
      if (activeFirst) {
        const rRes = await api.get(`/api/routing/accidents/${activeFirst.id}`);
        setRoutes(rRes.data || []);
      } else {
        setRoutes([]);
      }
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load responder dashboard"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify, statusFilter, severityFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (lastEvent?.event && ["accident_alert", "accident_updated", "accident_cancelled"].includes(lastEvent.event)) {
      loadAll();
    }
  }, [lastEvent?.receivedAt, loadAll]);

  const filtered = accidents.filter((a) =>
    !query ? true : a.incident_code.toLowerCase().includes(query.toLowerCase()) || (a.notes || "").toLowerCase().includes(query.toLowerCase())
  );
  const activeCount = accidents.filter((a) => !["resolved", "false_alarm"].includes(a.status)).length;
  const verifyCount = accidents.filter((a) => a.status === "verification_required").length;
  const availAmb = ambulances.filter((a) => a.status === "available").length;
  const availHosp = hospitals.filter((h) => h.status === "available" && h.available_beds > 0).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-50">Emergency Response Command</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Active triage queue, live fleet availability, resource dispatch & Dijkstra response routing
          </p>
        </div>
        <button type="button" onClick={loadAll} className="btn-secondary text-xs">
          <RefreshCw className="w-3.5 h-3.5" /> Refresh Board
        </button>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard title="Active Incidents" value={activeCount} subtitle="Excluding resolved & false alarms" icon={ShieldAlert} accent={activeCount > 0 ? "rose" : "emerald"} />
        <MetricCard title="Pending Verification" value={verifyCount} subtitle="Require responder triage check" icon={AlertTriangle} accent={verifyCount > 0 ? "amber" : "sky"} />
        <MetricCard title="Available Ambulances" value={`${availAmb} / ${ambulances.length}`} subtitle="Ready for immediate dispatch" icon={Ambulance} accent="sky" />
        <MetricCard title="Hospitals Available" value={`${availHosp} / ${hospitals.length}`} subtitle="Open ER with beds > 0" icon={Building2} accent="emerald" />
      </div>

      {/* Map */}
      <div className="glass-panel p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">Live Incident & Resource Map</h3>
          <span className="text-[11px] text-slate-400">
            Routes shown are theoretical shortest paths (non-live traffic)
          </span>
        </div>
        <EmergencyMap
          height="380px"
          accidents={filtered}
          hospitals={hospitals}
          ambulances={ambulances}
          policeStations={police}
          routes={routes}
        />
      </div>

      {/* Filters & Table */}
      <div className="glass-panel p-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-sky-400" /> Incident Dispatch Queue
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2.5" />
              <input
                placeholder="Search code or notes..."
                className="input-field pl-8 py-1.5 text-xs w-48"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>
            <select className="input-field py-1.5 text-xs w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              {STATUSES.map((s) => (
                <option key={s || "all"} value={s}>
                  {s ? s.replace(/_/g, " ") : "All Statuses"}
                </option>
              ))}
            </select>
            <select className="input-field py-1.5 text-xs w-auto" value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
              <option value="">All Severities</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        </div>

        {loading ? (
          <p className="text-xs text-slate-400 py-4 text-center">Loading incidents...</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 uppercase border-b border-navy-700">
                <tr>
                  <th className="py-2 pr-3">Incident</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Preliminary Severity</th>
                  <th className="py-2 pr-3">Confidence</th>
                  <th className="py-2 pr-3">Peak IMU</th>
                  <th className="py-2 pr-3">Detected At</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-800">
                {filtered.map((a) => (
                  <tr key={a.id} className="hover:bg-navy-800/40">
                    <td className="py-2.5 pr-3">
                      <span className="font-semibold text-slate-100">{a.incident_code}</span>
                      {a.is_simulated && <span className="ml-2"><StatusBadge value="simulated" label="SIM" /></span>}
                    </td>
                    <td className="py-2.5 pr-3"><StatusBadge value={a.status} /></td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge value={a.severity_level} label={`${a.severity_level} (${a.severity_score})`} />
                    </td>
                    <td className="py-2.5 pr-3 tabular-nums">{Math.round(a.accident_confidence * 100)}%</td>
                    <td className="py-2.5 pr-3 tabular-nums text-slate-300">
                      {a.peak_accel_g.toFixed(1)}g / {a.peak_gyro_dps.toFixed(0)} dps
                    </td>
                    <td className="py-2.5 pr-3 whitespace-nowrap text-slate-400">
                      {new Date(a.detected_at).toLocaleString()}
                    </td>
                    <td className="py-2.5">
                      <Link to={`/incidents/${a.id}`} className="btn-secondary text-[11px] py-1 px-2.5">
                        Manage →
                      </Link>
                    </td>
                  </tr>
                ))}
                {!filtered.length && (
                  <tr>
                    <td colSpan={7} className="py-6 text-center text-slate-400">
                      No incidents match your filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
