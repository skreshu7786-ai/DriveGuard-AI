import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Battery,
  Compass,
  Cpu,
  Gauge,
  MapPin,
  Move3d,
  Play,
  Radio,
  RefreshCw,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import SensorChart from "../components/SensorChart";
import StatusBadge from "../components/StatusBadge";

const SCENARIOS = [
  { id: "normal_driving", label: "Normal Driving", desc: "Smooth ~1g accel, minimal gyro" },
  { id: "pothole_bump", label: "Pothole Bump (1 Spike)", desc: "Tests anti-false-alarm filter" },
  { id: "single_spike_false_positive", label: "Single High-G Spike", desc: "Should NOT auto-confirm crash" },
  { id: "harsh_braking", label: "Harsh Braking", desc: "Deceleration warning ~2.4g" },
  { id: "moderate_collision", label: "Moderate Collision", desc: "Multi-sample impact -> verification" },
  { id: "severe_collision", label: "Severe Collision", desc: "High-G burst + injury triage" },
  { id: "rollover_crash", label: "Rollover Crash", desc: "High-G + >220 dps gyro burst" },
];

export default function IoTSensorsPage() {
  const { notify } = useToast();
  const { lastEvent } = useWebSocket();

  const [vehicles, setVehicles] = useState([]);
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [readings, setReadings] = useState([]);
  const [chartMode, setChartMode] = useState("magnitude");
  const [scenario, setScenario] = useState("single_spike_false_positive");
  const [samples, setSamples] = useState(6);
  const [injuries, setInjuries] = useState(0);
  const [visionScore, setVisionScore] = useState("");
  const [running, setRunning] = useState(false);
  const [lastSimResult, setLastSimResult] = useState(null);

  const loadData = useCallback(
    async (vid) => {
      try {
        const vRes = await api.get("/api/vehicles");
        setVehicles(vRes.data || []);
        const targetId = vid || selectedVehicleId || (vRes.data?.[0] ? String(vRes.data[0].id) : "");
        if (targetId && targetId !== selectedVehicleId) setSelectedVehicleId(targetId);
        const url = targetId
          ? `/api/sensors/readings?vehicle_id=${targetId}&limit=50`
          : "/api/sensors/readings?limit=50";
        const rRes = await api.get(url);
        setReadings(rRes.data || []);
      } catch (err) {
        notify(getErrorMessage(err, "Failed to load sensor data"), "error");
      }
    },
    [notify, selectedVehicleId]
  );

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (lastEvent?.event === "sensor_reading" || lastEvent?.event === "simulation_completed") {
      loadData(selectedVehicleId);
    }
  }, [lastEvent?.receivedAt, loadData, selectedVehicleId]);

  const handleSimulate = async (e) => {
    e.preventDefault();
    if (!selectedVehicleId) {
      notify("Select a vehicle first", "warning");
      return;
    }
    setRunning(true);
    try {
      const activeVeh = vehicles.find((v) => String(v.id) === String(selectedVehicleId));
      const payload = {
        vehicle_id: Number(selectedVehicleId),
        scenario,
        samples: Number(samples),
        latitude: activeVeh?.last_lat || 17.4239,
        longitude: activeVeh?.last_lng || 78.4583,
        reported_injuries: Number(injuries),
        vision_override_score: visionScore !== "" ? Number(visionScore) : null,
      };
      const res = await api.post("/api/sensors/simulate", payload);
      setLastSimResult(res.data);
      const created = res.data.fusion_result?.incident_created;
      notify(res.data.fusion_result?.message || "Simulation complete", created ? "warning" : "success");
      loadData(selectedVehicleId);
    } catch (err) {
      notify(getErrorMessage(err, "Simulation failed"), "error");
    } finally {
      setRunning(false);
    }
  };

  const activeVehicle = vehicles.find((v) => String(v.id) === String(selectedVehicleId));
  const latest = readings[0] || null;
  const batteryPct = latest?.battery_pct;
  const batteryV = latest?.battery_voltage;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight flex flex-wrap items-center gap-2">
            IoT Sensor Monitoring
            {activeVehicle ? (
              activeVehicle.sim_mode ? (
                <StatusBadge value="simulated" label="SIMULATION MODE" />
              ) : (
                <StatusBadge value="hardware" label="REAL HARDWARE" />
              )
            ) : null}
          </h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            ESP32 + MPU6050 (6-axis IMU) + NEO-6M GPS telemetry via <code>/api/sensors/ingest</code>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            className="input-field w-auto py-1.5 text-xs"
            value={selectedVehicleId}
            onChange={(e) => {
              setSelectedVehicleId(e.target.value);
              loadData(e.target.value);
            }}
          >
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.plate_number} • {v.esp32_device_id}
              </option>
            ))}
          </select>
          <button type="button" onClick={() => loadData(selectedVehicleId)} className="btn-secondary py-1.5 text-xs">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {/* Technical Readout Grid: Accel XYZ, Gyro XYZ, Speed, GPS, Connection, Battery */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {/* Accelerometer X/Y/Z */}
        <div className="dg-card p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
              <Move3d className="w-3.5 h-3.5 text-[#00D9F5]" /> Accelerometer (g)
            </p>
            <span className="text-[11px] font-mono text-[#FF4057]">
              |a| {latest ? latest.accel_magnitude_g.toFixed(2) : "—"} g
            </span>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="dg-inset p-2">
              <p className="text-[10px] font-mono text-[#00D9F5]">X</p>
              <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">
                {latest ? latest.accel_x.toFixed(2) : "—"}
              </p>
            </div>
            <div className="dg-inset p-2">
              <p className="text-[10px] font-mono text-[#FFB020]">Y</p>
              <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">
                {latest ? latest.accel_y.toFixed(2) : "—"}
              </p>
            </div>
            <div className="dg-inset p-2">
              <p className="text-[10px] font-mono text-[#00D6A0]">Z</p>
              <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">
                {latest ? latest.accel_z.toFixed(2) : "—"}
              </p>
            </div>
          </div>
        </div>

        {/* Gyroscope X/Y/Z */}
        <div className="dg-card p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
              <Compass className="w-3.5 h-3.5 text-[#FFB020]" /> Gyroscope (deg/s)
            </p>
            <span className="text-[11px] font-mono text-[#00D9F5]">
              |ω| {latest ? latest.gyro_magnitude_dps.toFixed(1) : "—"} dps
            </span>
          </div>
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="dg-inset p-2">
              <p className="text-[10px] font-mono text-[#00D9F5]">X</p>
              <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">
                {latest ? latest.gyro_x.toFixed(1) : "—"}
              </p>
            </div>
            <div className="dg-inset p-2">
              <p className="text-[10px] font-mono text-[#FFB020]">Y</p>
              <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">
                {latest ? latest.gyro_y.toFixed(1) : "—"}
              </p>
            </div>
            <div className="dg-inset p-2">
              <p className="text-[10px] font-mono text-[#FF4057]">Z</p>
              <p className="text-sm font-mono font-bold text-[#E8F0FA] tabular-nums">
                {latest ? latest.gyro_z.toFixed(1) : "—"}
              </p>
            </div>
          </div>
        </div>

        {/* Speed */}
        <div className="dg-card p-4 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
              <Gauge className="w-3.5 h-3.5 text-[#00D6A0]" /> Vehicle Speed
            </p>
            <p className="text-3xl font-mono font-bold text-[#E8F0FA] mt-1 tabular-nums">
              {latest ? `${latest.speed_kmh.toFixed(1)}` : "—"}{" "}
              <span className="text-xs font-normal text-[#91A1B7]">km/h</span>
            </p>
          </div>
          {latest ? (
            latest.is_simulated ? (
              <StatusBadge value="simulated" />
            ) : (
              <StatusBadge value="hardware" />
            )
          ) : null}
        </div>

        {/* GPS Lat / Lon */}
        <div className="dg-card p-4 space-y-1.5">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
            <MapPin className="w-3.5 h-3.5 text-[#00D9F5]" /> GPS Coordinates (NEO-6M)
          </p>
          <div className="grid grid-cols-2 gap-2 pt-1 font-mono text-xs">
            <div className="dg-inset p-2">
              <span className="text-[10px] text-[#91A1B7] block">LATITUDE</span>
              <span className="text-[#E8F0FA] font-bold">
                {latest?.latitude != null
                  ? latest.latitude.toFixed(5)
                  : activeVehicle?.last_lat != null
                  ? activeVehicle.last_lat.toFixed(5)
                  : "No Fix"}
              </span>
            </div>
            <div className="dg-inset p-2">
              <span className="text-[10px] text-[#91A1B7] block">LONGITUDE</span>
              <span className="text-[#E8F0FA] font-bold">
                {latest?.longitude != null
                  ? latest.longitude.toFixed(5)
                  : activeVehicle?.last_lng != null
                  ? activeVehicle.last_lng.toFixed(5)
                  : "No Fix"}
              </span>
            </div>
          </div>
        </div>

        {/* Device Connection */}
        <div className="dg-card p-4 flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
              <Radio className="w-3.5 h-3.5 text-[#00D6A0]" /> Device Connection
            </p>
            <p className="text-sm font-mono font-bold text-[#E8F0FA] mt-1 truncate">
              {activeVehicle?.esp32_device_id || "No device"}
            </p>
            <p className="text-[11px] text-[#91A1B7] mt-0.5 truncate">
              Last seen: {activeVehicle?.last_seen_at ? new Date(activeVehicle.last_seen_at).toLocaleString() : "never"}
            </p>
          </div>
          <StatusBadge value={activeVehicle?.is_connected ? "online" : "offline"} />
        </div>

        {/* Battery Info (honest when unavailable) */}
        <div className="dg-card p-4 space-y-2">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#91A1B7] flex items-center gap-1.5">
              <Battery className="w-3.5 h-3.5 text-[#00D6A0]" /> Device Battery
            </p>
            <span className="text-[10px] font-mono text-[#91A1B7]">
              {batteryV != null ? `${batteryV.toFixed(2)} V` : "No voltage"}
            </span>
          </div>
          {batteryPct != null ? (
            <>
              <p className="text-2xl font-mono font-bold text-[#E8F0FA] tabular-nums">
                {batteryPct.toFixed(0)}%
              </p>
              <div className="h-2 rounded-full bg-[#070B12] border border-[#1D2B3D] overflow-hidden">
                <div
                  className={`h-full ${
                    batteryPct >= 50 ? "bg-[#00D6A0]" : batteryPct >= 20 ? "bg-[#FFB020]" : "bg-[#FF4057]"
                  }`}
                  style={{ width: `${Math.min(100, Math.max(0, batteryPct))}%` }}
                />
              </div>
            </>
          ) : (
            <p className="text-xs font-mono text-[#91A1B7] pt-1">N/A — not reported by current hardware packet</p>
          )}
        </div>
      </div>

      {/* Simulator + Multi-Mode Chart */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <form onSubmit={handleSimulate} className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold flex items-center gap-2 text-[#00D9F5]">
            <Cpu className="w-4 h-4" /> ESP32 Telemetry Simulator
          </h3>
          <p className="text-[11px] text-[#FFB020] bg-[#FFB020]/10 border border-[#FFB020]/30 rounded-lg p-2.5 flex items-start gap-2">
            <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            All packets generated here are tagged <code>is_simulated=true</code> and separated from real ESP32 hardware data.
          </p>
          <div className="space-y-2.5 text-xs">
            <div>
              <label className="block text-[#91A1B7] mb-1">Scenario</label>
              <select className="input-field" value={scenario} onChange={(e) => setScenario(e.target.value)}>
                {SCENARIOS.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label} — {s.desc}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[#91A1B7] mb-1">Sample Count</label>
                <input type="number" min="1" max="25" className="input-field" value={samples} onChange={(e) => setSamples(e.target.value)} />
              </div>
              <div>
                <label className="block text-[#91A1B7] mb-1">Reported Injuries</label>
                <input type="number" min="0" max="20" className="input-field" value={injuries} onChange={(e) => setInjuries(e.target.value)} />
              </div>
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Optional Sim Vision Score (0.0–1.0)</label>
              <input
                type="number"
                step="0.05"
                min="0"
                max="1"
                placeholder="Blank for sensor-only fusion"
                className="input-field"
                value={visionScore}
                onChange={(e) => setVisionScore(e.target.value)}
              />
            </div>
          </div>
          <button type="submit" disabled={running} className="btn-primary w-full text-xs">
            <Play className="w-4 h-4" /> {running ? "Sending Telemetry..." : "Run Scenario Simulation"}
          </button>

          {lastSimResult?.fusion_result && (
            <div className="dg-inset p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#E8F0FA]">Fusion Output</span>
                <StatusBadge value={lastSimResult.fusion_result.status} />
              </div>
              <p className="text-[#91A1B7]">{lastSimResult.fusion_result.message}</p>
              <p className="font-mono text-[11px] text-[#E8F0FA]">
                Confidence: {(lastSimResult.fusion_result.accident_confidence * 100).toFixed(1)}% • Sensor:{" "}
                {lastSimResult.fusion_result.sensor_score} • Vision: {lastSimResult.fusion_result.vision_score}
              </p>
              {lastSimResult.fusion_result.accident && (
                <Link
                  to={`/incidents/${lastSimResult.fusion_result.accident.id}`}
                  className="inline-block text-[#00D9F5] hover:underline font-mono pt-1"
                >
                  Open Incident {lastSimResult.fusion_result.accident.incident_code} →
                </Link>
              )}
            </div>
          )}
        </form>

        <div className="xl:col-span-2 dg-card p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#E8F0FA]">Real-Time Telemetry Charts</h3>
            <div className="flex gap-1.5">
              {[
                { id: "magnitude", label: "Magnitude" },
                { id: "accel", label: "Accel XYZ" },
                { id: "gyro", label: "Gyro XYZ" },
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setChartMode(tab.id)}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-mono border transition ${
                    chartMode === tab.id
                      ? "bg-[#00D9F5]/15 border-[#00D9F5]/50 text-[#00D9F5] font-semibold"
                      : "bg-[#0B1220] border-[#1D2B3D] text-[#91A1B7] hover:text-[#E8F0FA]"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>
          <SensorChart readings={readings} height={320} mode={chartMode} />
        </div>
      </div>

      {/* Readings Table */}
      <div className="dg-card p-4 space-y-3">
        <h3 className="text-sm font-semibold text-[#E8F0FA]">Recent Sensor Readings</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2 pr-3">Accel XYZ (g)</th>
                <th className="py-2 pr-3">Gyro XYZ (dps)</th>
                <th className="py-2 pr-3">Speed</th>
                <th className="py-2 pr-3">Battery</th>
                <th className="py-2 pr-3">GPS</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {readings.slice(0, 25).map((r) => (
                <tr key={r.id} className={r.is_anomalous ? "bg-[#FF4057]/10" : "hover:bg-[#131F31]/60"}>
                  <td className="py-2 pr-3 whitespace-nowrap font-mono text-[#91A1B7]">
                    {new Date(r.server_timestamp).toLocaleTimeString()}
                  </td>
                  <td className="py-2 pr-3">
                    {r.is_simulated ? (
                      <StatusBadge value="simulated" />
                    ) : (
                      <StatusBadge value="hardware" label={r.source.toUpperCase()} />
                    )}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-[#E8F0FA]">
                    {r.accel_x.toFixed(2)}, {r.accel_y.toFixed(2)}, {r.accel_z.toFixed(2)}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-[#91A1B7]">
                    {r.gyro_x.toFixed(1)}, {r.gyro_y.toFixed(1)}, {r.gyro_z.toFixed(1)}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums">{r.speed_kmh.toFixed(1)} km/h</td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-[#91A1B7]">
                    {r.battery_pct != null ? `${r.battery_pct.toFixed(0)}%` : "N/A"}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-[#91A1B7]">
                    {r.latitude != null ? `${r.latitude.toFixed(4)}, ${r.longitude.toFixed(4)}` : "No Fix"}
                  </td>
                  <td className="py-2">
                    {r.is_anomalous ? (
                      <span className="font-mono text-[#FF4057] font-bold">ANOMALY</span>
                    ) : (
                      <span className="font-mono text-[#00D6A0]">NORMAL</span>
                    )}
                  </td>
                </tr>
              ))}
              {!readings.length && (
                <tr>
                  <td colSpan={8} className="py-6 text-center text-[#91A1B7]">
                    No readings recorded for this vehicle yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
