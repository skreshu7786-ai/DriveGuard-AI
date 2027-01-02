import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Car,
  ChevronRight,
  Cpu,
  Eye,
  MapPin,
  Radio,
  RefreshCw,
  ShieldAlert,
  Users,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import MetricCard from "../components/MetricCard";
import StatusBadge from "../components/StatusBadge";
import SensorChart from "../components/SensorChart";
import EmergencyMap from "../components/EmergencyMap";

export default function DashboardPage() {
  const { notify } = useToast();
  const { lastEvent, connected } = useWebSocket();
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadOverview = useCallback(async () => {
    try {
      const res = await api.get("/api/analytics/overview");
      setOverview(res.data);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load dashboard overview"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  useEffect(() => {
    if (
      lastEvent?.event &&
      [
        "sensor_reading",
        "accident_alert",
        "accident_updated",
        "accident_cancelled",
        "driver_warning",
        "simulation_completed",
      ].includes(lastEvent.event)
    ) {
      loadOverview();
    }
  }, [lastEvent?.receivedAt, loadOverview]);

  if (loading && !overview) {
    return (
      <div className="p-10 text-center text-sm font-mono text-[#91A1B7]">
        Loading live vehicle safety telemetry…
      </div>
    );
  }

  const totals = overview?.totals || {
    total_vehicles: 0,
    active_drivers: 0,
    online_iot_devices: 0,
    current_emergencies: 0,
  };
  const vehicles = overview?.vehicles || [];
  const activeAccidents = overview?.active_accidents || [];
  const readings = overview?.recent_readings || [];
  const activity = overview?.recent_activity || [];
  const alertness = overview?.latest_alertness_index;
  const lm = overview?.latest_monitoring;
  const highCritCount = activeAccidents.filter((a) => a.severity_level === "high").length;

  const firstVeh = vehicles.find((v) => v.last_lat != null && v.last_lng != null);
  const mapCenter = firstVeh
    ? [firstVeh.last_lat, firstVeh.last_lng]
    : activeAccidents[0]
    ? [activeAccidents[0].latitude, activeAccidents[0].longitude]
    : [17.4239, 78.4583];

  const alertnessColor =
    alertness == null ? "#1D2B3D" : alertness >= 75 ? "#00D6A0" : alertness >= 50 ? "#FFB020" : "#FF4057";
  const alertnessText =
    alertness == null ? "text-[#91A1B7]" : alertness >= 75 ? "text-[#00D6A0]" : alertness >= 50 ? "text-[#FFB020]" : "text-[#FF4057]";
  const r = 40;
  const circ = 2 * Math.PI * r;
  const dash = alertness != null ? (Math.max(0, Math.min(100, alertness)) / 100) * circ : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Safety Command Dashboard</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Live database telemetry, driver alertness monitoring, accident alerts & fleet GPS status
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`px-2.5 py-1 rounded-lg border text-[10px] font-mono uppercase flex items-center gap-1.5 ${
              connected
                ? "bg-[#00D6A0]/10 border-[#00D6A0]/35 text-[#00D6A0]"
                : "bg-[#FFB020]/10 border-[#FFB020]/35 text-[#FFB020]"
            }`}
          >
            <span className={`w-1.5 h-1.5 rounded-full ${connected ? "bg-[#00D6A0] animate-pulse" : "bg-[#FFB020]"}`} />
            {connected ? "WS Live" : "WS Reconnecting"}
          </span>
          <button type="button" onClick={loadOverview} className="btn-secondary text-xs py-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          <Link to="/monitoring" className="btn-primary text-xs py-1.5">
            <Eye className="w-3.5 h-3.5" /> Driver HUD
          </Link>
        </div>
      </div>

      {/* Critical Emergency Alert Strip */}
      {highCritCount > 0 && (
        <Link
          to="/accidents"
          className="dg-card dg-card-critical p-3.5 flex items-center justify-between gap-3 hover:brightness-110 transition"
        >
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-[#FF4057]/20 text-[#FF4057]">
              <ShieldAlert className="w-5 h-5 animate-pulse" />
            </div>
            <div>
              <p className="text-xs font-mono font-bold text-[#FF4057] uppercase tracking-wider">
                {highCritCount} High-Severity Emergency Alert{highCritCount > 1 ? "s" : ""} Active
              </p>
              <p className="text-xs text-[#E8F0FA]">
                Open Accident Detection or Emergency Management to verify and coordinate dispatch.
              </p>
            </div>
          </div>
          <ChevronRight className="w-5 h-5 text-[#FF4057] shrink-0" />
        </Link>
      )}

      {/* Top KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Total Vehicles"
          value={totals.total_vehicles}
          subtitle={`${vehicles.filter((v) => v.sim_mode).length} simulated • ${vehicles.filter((v) => !v.sim_mode).length} hardware`}
          icon={Car}
          accent="cyan"
        />
        <MetricCard
          title="Active Drivers"
          value={totals.active_drivers}
          subtitle={`AI Pipeline: ${overview?.ai_pipeline_online ? "ONLINE" : "OFFLINE"}`}
          icon={Users}
          accent="teal"
        />
        <MetricCard
          title="Online IoT Devices"
          value={totals.online_iot_devices}
          subtitle={`Out of ${totals.total_vehicles} ESP32 units`}
          icon={Radio}
          accent={totals.online_iot_devices > 0 ? "teal" : "warning"}
        />
        <MetricCard
          title="Current Emergencies"
          value={totals.current_emergencies}
          subtitle={highCritCount > 0 ? `${highCritCount} high severity active` : "No critical incidents"}
          icon={AlertTriangle}
          accent={totals.current_emergencies > 0 ? "critical" : "teal"}
        />
      </div>

      {/* Main Grid: Alertness + Accidents + Telemetry */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Driver Alertness Index */}
        <div className="xl:col-span-4 dg-card p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Eye className="w-4 h-4 text-[#00D9F5]" /> Driver Alertness Index
            </h3>
            <Link to="/monitoring" className="text-[11px] text-[#00D9F5] hover:underline font-mono">
              Open HUD →
            </Link>
          </div>
          <div className="flex items-center gap-4">
            <div className="relative w-24 h-24 shrink-0">
              <svg viewBox="0 0 96 96" className="w-full h-full -rotate-90">
                <circle cx="48" cy="48" r={r} fill="none" stroke="#1D2B3D" strokeWidth="8" />
                <circle
                  cx="48"
                  cy="48"
                  r={r}
                  fill="none"
                  stroke={alertnessColor}
                  strokeWidth="8"
                  strokeLinecap="round"
                  strokeDasharray={`${dash} ${circ}`}
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className={`text-xl font-mono font-bold tabular-nums ${alertnessText}`}>
                  {alertness != null ? Math.round(alertness) : "—"}
                </span>
                <span className="text-[9px] font-mono text-[#91A1B7]">AVG</span>
              </div>
            </div>
            <div className="space-y-1.5 text-xs flex-1 min-w-0">
              <div className="flex justify-between">
                <span className="text-[#91A1B7]">Pipeline</span>
                <StatusBadge
                  value={overview?.ai_pipeline_online ? "online" : "ai_pipeline_offline"}
                  label={overview?.ai_pipeline_online ? "ONLINE" : "OFFLINE"}
                />
              </div>
              <div className="flex justify-between">
                <span className="text-[#91A1B7]">Latest EAR</span>
                <span className="font-mono text-[#E8F0FA]">{lm?.ear_avg != null ? lm.ear_avg.toFixed(3) : "—"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#91A1B7]">Latest MAR</span>
                <span className="font-mono text-[#E8F0FA]">{lm?.mar != null ? lm.mar.toFixed(3) : "—"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#91A1B7]">Source</span>
                <span className="font-mono text-[#00D9F5] uppercase">
                  {lm ? (lm.is_simulated ? "SIM" : "WEBCAM") : "NONE"}
                </span>
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-[#1D2B3D] space-y-2">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7]">
                Accident Monitoring
              </p>
              <Link to="/accidents" className="text-[11px] text-[#00D9F5] hover:underline font-mono">
                View All
              </Link>
            </div>
            {activeAccidents.length === 0 ? (
              <div className="dg-inset p-3 text-xs text-[#00D6A0] flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-[#00D6A0]" />
                All monitored vehicles clear — no active emergencies.
              </div>
            ) : (
              <ul className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {activeAccidents.slice(0, 4).map((a) => (
                  <li
                    key={a.id}
                    className={`p-2.5 rounded-lg border text-xs ${
                      a.severity_level === "high"
                        ? "bg-[#FF4057]/10 border-[#FF4057]/45"
                        : "bg-[#0B1220] border-[#1D2B3D]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Link
                        to={`/incidents/${a.id}`}
                        className="font-mono font-bold text-[#00D9F5] hover:underline"
                      >
                        {a.incident_code}
                      </Link>
                      <StatusBadge value={a.severity_level} />
                    </div>
                    <p className="text-[11px] text-[#91A1B7] mt-1 font-mono">
                      {a.vehicle_plate || "Vehicle"} • {a.peak_accel_g}g • {Math.round(a.accident_confidence * 100)}% conf
                      {a.is_simulated ? " • [SIM]" : ""}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Real-time Telemetry Chart */}
        <div className="xl:col-span-8 dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Activity className="w-4 h-4 text-[#00D9F5]" /> Real-Time Telemetry Stream
            </h3>
            <Link to="/sensors" className="text-[11px] text-[#00D9F5] hover:underline font-mono">
              Open IoT Monitor →
            </Link>
          </div>
          <SensorChart readings={readings} height={290} mode="magnitude" />
        </div>
      </div>

      {/* Bottom Grid: Live Vehicles + GPS Map + Recent Activity */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-5 dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#00D9F5]" /> Live Vehicle Monitoring
            </h3>
            <Link to="/vehicles" className="text-[11px] text-[#00D9F5] hover:underline font-mono">
              Manage →
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
                <tr>
                  <th className="py-2 pr-2">Vehicle</th>
                  <th className="py-2 pr-2">ESP32</th>
                  <th className="py-2 pr-2">Speed</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1D2B3D]/60">
                {vehicles.slice(0, 6).map((v) => (
                  <tr key={v.id} className="hover:bg-[#131F31]/60">
                    <td className="py-2 pr-2">
                      <p className="font-semibold text-[#E8F0FA]">{v.plate_number}</p>
                      <p className="text-[10px] text-[#91A1B7]">{v.driver_name || "Unassigned"}</p>
                    </td>
                    <td className="py-2 pr-2 font-mono text-[11px] text-[#00D9F5]">
                      {v.esp32_device_id}
                    </td>
                    <td className="py-2 pr-2 font-mono tabular-nums text-[#E8F0FA]">
                      {v.last_speed_kmh != null ? `${Math.round(v.last_speed_kmh)} km/h` : "—"}
                    </td>
                    <td className="py-2">
                      <StatusBadge
                        value={v.is_connected ? "online" : "offline"}
                        label={v.is_connected ? (v.sim_mode ? "ONLINE·SIM" : "ONLINE") : "OFFLINE"}
                      />
                    </td>
                  </tr>
                ))}
                {!vehicles.length && (
                  <tr>
                    <td colSpan={4} className="py-6 text-center text-[#91A1B7]">
                      No vehicles registered yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="xl:col-span-4 dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <MapPin className="w-4 h-4 text-[#00D6A0]" /> Live Fleet GPS Map
            </h3>
            <Link to="/map" className="text-[11px] text-[#00D9F5] hover:underline font-mono">
              Full Map →
            </Link>
          </div>
          <EmergencyMap
            center={mapCenter}
            zoom={12}
            height="250px"
            vehicles={vehicles}
            accidents={activeAccidents}
          />
        </div>

        <div className="xl:col-span-3 dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Recent Activity</h3>
          <ul className="space-y-2 max-h-[250px] overflow-y-auto pr-1 text-xs">
            {activity.map((item) => (
              <li key={item.id} className="dg-inset p-2.5 space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <Link to={item.link} className="font-semibold text-[#E8F0FA] hover:text-[#00D9F5] truncate">
                    {item.title}
                  </Link>
                  {item.is_simulated && (
                    <span className="text-[9px] font-mono text-[#00D9F5] shrink-0">SIM</span>
                  )}
                </div>
                <p className="text-[11px] text-[#91A1B7] truncate">{item.detail}</p>
                <p className="text-[10px] font-mono text-[#91A1B7]/70">
                  {new Date(item.timestamp).toLocaleString()}
                </p>
              </li>
            ))}
            {!activity.length && (
              <li className="py-6 text-center text-[#91A1B7]">No recent events recorded.</li>
            )}
          </ul>
        </div>
      </div>
    </div>
  );
}
