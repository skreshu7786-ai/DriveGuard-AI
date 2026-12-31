import { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, Radio, RefreshCw } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import MetricCard from "../components/MetricCard";
import StatusBadge from "../components/StatusBadge";

const SEV_COLORS = { low: "#00D6A0", medium: "#FFB020", high: "#FF4057" };
const TOOLTIP_STYLE = {
  backgroundColor: "#0B1220",
  border: "1px solid #1D2B3D",
  borderRadius: "10px",
  fontSize: "12px",
  color: "#E8F0FA",
};

export default function AnalyticsPage() {
  const { notify } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadAnalytics = useCallback(async () => {
    try {
      const res = await api.get("/api/analytics/summary");
      setData(res.data);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load analytics"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const downloadCsv = async (endpoint, filename) => {
    try {
      const res = await api.get(endpoint, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "text/csv" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      window.URL.revokeObjectURL(url);
      notify(`Downloaded ${filename}`, "success");
    } catch (err) {
      notify(getErrorMessage(err, "CSV export failed"), "error");
    }
  };

  if (loading || !data) {
    return (
      <div className="p-8 text-center text-sm font-mono text-[#91A1B7]">
        Computing live database analytics…
      </div>
    );
  }

  const uptime = data.iot_uptime || {};
  const fatigueTrends = data.fatigue_trends || [];
  const vehiclePerf = data.vehicle_performance || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Safety Analytics & Reports</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Live SQL-aggregated accident trends, driver fatigue metrics, vehicle performance & IoT uptime
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={loadAnalytics} className="btn-secondary text-xs py-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          <button
            type="button"
            onClick={() => downloadCsv("/api/analytics/export/monitoring.csv", "driveguard_monitoring_report.csv")}
            className="btn-teal text-xs py-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Monitoring CSV
          </button>
          <button
            type="button"
            onClick={() => downloadCsv("/api/analytics/export/accidents.csv", "driveguard_accidents_report.csv")}
            className="btn-primary text-xs py-1.5"
          >
            <Download className="w-3.5 h-3.5" /> Accidents CSV
          </button>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Total Incidents"
          value={data.totals.accidents}
          subtitle={`${data.totals.simulated_accidents} simulated • ${data.totals.active_accidents} active`}
          accent="cyan"
        />
        <MetricCard
          title="False-Alarm Rate"
          value={`${data.totals.false_alarm_rate_pct}%`}
          subtitle={`${data.totals.false_alarms} cancelled false alarms`}
          accent="warning"
        />
        <MetricCard
          title="Drowsy / Phone Events"
          value={`${data.drowsiness_stats.drowsy_events} / ${data.distraction_stats.phone_detected_events}`}
          subtitle={`Out of ${data.drowsiness_stats.total_frames} monitoring frames`}
          accent="critical"
        />
        <MetricCard
          title="IoT Device Uptime"
          value={`${uptime.uptime_pct ?? 0}%`}
          subtitle={`${uptime.connected_devices ?? 0}/${uptime.total_devices ?? 0} ESP32 online • Amb util ${data.resource_utilization.ambulance_utilization_pct}%`}
          icon={Radio}
          accent="teal"
        />
      </div>

      {/* Charts Row 1: Accident Trends + Severity Distribution */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Accident Trends by Day</h3>
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={data.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1D2B3D" />
                <XAxis dataKey="date" stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
                <YAxis stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} allowDecimals={false} />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="total" name="Total" stroke="#00D9F5" strokeWidth={2.2} />
                <Line type="monotone" dataKey="high" name="High Sev" stroke="#FF4057" strokeWidth={2} />
                <Line type="monotone" dataKey="false_alarm" name="False Alarm" stroke="#91A1B7" strokeWidth={1.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Preliminary Severity Distribution</h3>
          <div className="h-64">
            <ResponsiveContainer>
              <PieChart>
                <Pie
                  data={data.severity_distribution}
                  dataKey="count"
                  nameKey="level"
                  cx="50%"
                  cy="50%"
                  outerRadius={84}
                  label={(entry) => `${entry.level}: ${entry.count}`}
                >
                  {data.severity_distribution.map((entry) => (
                    <Cell key={entry.level} fill={SEV_COLORS[entry.level] || "#00D9F5"} />
                  ))}
                </Pie>
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2: Driver Fatigue Trends + Vehicle Performance */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Driver Fatigue Trends</h3>
          {fatigueTrends.length ? (
            <div className="h-64">
              <ResponsiveContainer>
                <LineChart data={fatigueTrends}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1D2B3D" />
                  <XAxis dataKey="date" stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
                  <YAxis stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} allowDecimals={false} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line type="monotone" dataKey="drowsy" name="Drowsy" stroke="#FFB020" strokeWidth={2} />
                  <Line type="monotone" dataKey="critical" name="Critical" stroke="#FF4057" strokeWidth={2} />
                  <Line type="monotone" dataKey="phone" name="Phone" stroke="#00D9F5" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-xs text-[#91A1B7]">
              No monitoring fatigue trend data yet.
            </div>
          )}
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Vehicle Performance (Peak G & Anomalies)</h3>
          {vehiclePerf.length ? (
            <div className="h-64">
              <ResponsiveContainer>
                <BarChart data={vehiclePerf}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1D2B3D" />
                  <XAxis dataKey="plate_number" stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
                  <YAxis stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Bar dataKey="peak_accel_g" name="Peak Accel (g)" fill="#FF4057" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="anomaly_count" name="Anomalies" fill="#FFB020" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="avg_speed_kmh" name="Avg Speed (km/h)" fill="#00D9F5" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-64 flex items-center justify-center text-xs text-[#91A1B7]">
              No vehicles registered yet.
            </div>
          )}
        </div>
      </div>

      {/* Workflow Status Distribution */}
      <div className="dg-card p-4 space-y-3">
        <h3 className="text-sm font-semibold text-[#E8F0FA]">Incidents by Workflow Status</h3>
        <div className="h-56">
          <ResponsiveContainer>
            <BarChart data={data.status_distribution}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1D2B3D" />
              <XAxis dataKey="status" stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
              <YAxis stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} allowDecimals={false} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Bar dataKey="count" fill="#00D9F5" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* IoT Uptime & Response Times & Vehicle Performance Table */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 text-xs">
        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Emergency Response Times (Minutes)</h3>
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="dg-inset p-3">
              <p className="text-[#91A1B7]">To Dispatch</p>
              <p className="text-lg font-mono font-bold text-[#00D9F5] mt-1 tabular-nums">
                {data.response_times_min.avg_time_to_dispatch ?? "—"}
              </p>
              <p className="text-[10px] font-mono text-[#91A1B7]">n={data.response_times_min.samples.dispatch}</p>
            </div>
            <div className="dg-inset p-3">
              <p className="text-[#91A1B7]">To Arrival</p>
              <p className="text-lg font-mono font-bold text-[#FFB020] mt-1 tabular-nums">
                {data.response_times_min.avg_time_to_arrival ?? "—"}
              </p>
              <p className="text-[10px] font-mono text-[#91A1B7]">n={data.response_times_min.samples.arrival}</p>
            </div>
            <div className="dg-inset p-3">
              <p className="text-[#91A1B7]">To Resolve</p>
              <p className="text-lg font-mono font-bold text-[#00D6A0] mt-1 tabular-nums">
                {data.response_times_min.avg_time_to_resolve ?? "—"}
              </p>
              <p className="text-[10px] font-mono text-[#91A1B7]">n={data.response_times_min.samples.resolve}</p>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 text-center pt-2 border-t border-[#1D2B3D]">
            <div className="dg-inset p-2.5">
              <p className="text-[10px] font-mono text-[#91A1B7]">HW READINGS</p>
              <p className="font-mono font-bold text-[#00D6A0] mt-0.5">{uptime.hardware_readings ?? 0}</p>
            </div>
            <div className="dg-inset p-2.5">
              <p className="text-[10px] font-mono text-[#91A1B7]">SIM READINGS</p>
              <p className="font-mono font-bold text-[#00D9F5] mt-0.5">{uptime.simulated_readings ?? 0}</p>
            </div>
            <div className="dg-inset p-2.5">
              <p className="text-[10px] font-mono text-[#91A1B7]">ANOMALIES</p>
              <p className="font-mono font-bold text-[#FF4057] mt-0.5">{uptime.anomalous_readings ?? 0}</p>
            </div>
          </div>
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Accident Hotspots (~1.1 km grid)</h3>
          <table className="w-full text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-1.5">Coordinates</th>
                <th className="py-1.5">Incidents</th>
                <th className="py-1.5">High Sev</th>
                <th className="py-1.5">Codes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {data.hotspots.map((h, i) => (
                <tr key={i}>
                  <td className="py-2 font-mono tabular-nums">{h.latitude.toFixed(2)}, {h.longitude.toFixed(2)}</td>
                  <td className="py-2 font-mono font-semibold">{h.count}</td>
                  <td className="py-2 font-mono text-[#FF4057]">{h.high_severity_count}</td>
                  <td className="py-2 text-[#91A1B7] truncate max-w-[160px]">{h.incident_codes.join(", ")}</td>
                </tr>
              ))}
              {!data.hotspots.length && (
                <tr><td colSpan={4} className="py-4 text-center text-[#91A1B7]">No hotspot clusters yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Vehicle Performance Summary Table */}
      <div className="dg-card p-4 space-y-3 text-xs">
        <h3 className="text-sm font-semibold text-[#E8F0FA]">Vehicle Fleet Performance Breakdown</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-2 pr-3">Plate</th>
                <th className="py-2 pr-3">ESP32</th>
                <th className="py-2 pr-3">Mode</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Readings</th>
                <th className="py-2 pr-3">Anomalies</th>
                <th className="py-2 pr-3">Avg / Max Speed</th>
                <th className="py-2 pr-3">Peak Accel</th>
                <th className="py-2">Incidents</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {vehiclePerf.map((v) => (
                <tr key={v.vehicle_id} className="hover:bg-[#131F31]/60">
                  <td className="py-2 pr-3 font-semibold text-[#E8F0FA]">{v.plate_number}</td>
                  <td className="py-2 pr-3 font-mono text-[#00D9F5]">{v.esp32_device_id}</td>
                  <td className="py-2 pr-3">{v.sim_mode ? <StatusBadge value="simulated" /> : <StatusBadge value="hardware" />}</td>
                  <td className="py-2 pr-3"><StatusBadge value={v.is_connected ? "online" : "offline"} /></td>
                  <td className="py-2 pr-3 font-mono">{v.readings_count}</td>
                  <td className="py-2 pr-3 font-mono text-[#FFB020]">{v.anomaly_count}</td>
                  <td className="py-2 pr-3 font-mono">{v.avg_speed_kmh} / {v.max_speed_kmh} km/h</td>
                  <td className="py-2 pr-3 font-mono text-[#FF4057]">{v.peak_accel_g} g</td>
                  <td className="py-2 font-mono">{v.incidents_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
