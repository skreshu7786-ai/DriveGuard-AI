import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Camera,
  Car,
  Cpu,
  Eye,
  MapPin,
  Phone,
  Plus,
  Trash2,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import MetricCard from "../components/MetricCard";
import StatusBadge from "../components/StatusBadge";
import EmergencyMap from "../components/EmergencyMap";
import SensorChart from "../components/SensorChart";

export default function DriverDashboard() {
  const { notify } = useToast();
  const { lastEvent } = useWebSocket();

  const [driver, setDriver] = useState(null);
  const [vehicles, setVehicles] = useState([]);
  const [readings, setReadings] = useState([]);
  const [history, setHistory] = useState([]);
  const [accidents, setAccidents] = useState([]);
  const [contacts, setContacts] = useState([]);
  const [loading, setLoading] = useState(true);

  const [newContact, setNewContact] = useState({ name: "", relationship: "Family", phone: "", email: "" });

  const loadData = useCallback(async () => {
    try {
      const [drvRes, vehRes, monRes, accRes] = await Promise.all([
        api.get("/api/drivers").catch(() => ({ data: [] })),
        api.get("/api/vehicles"),
        api.get("/api/monitoring/history?limit=15"),
        api.get("/api/accidents"),
      ]);
      const activeDriver = drvRes.data?.[0] || null;
      setDriver(activeDriver);
      setVehicles(vehRes.data || []);
      setHistory(monRes.data || []);
      setAccidents(accRes.data || []);

      if (vehRes.data?.[0]) {
        const sRes = await api.get(`/api/sensors/readings?vehicle_id=${vehRes.data[0].id}&limit=30`);
        setReadings(sRes.data || []);
      }
      if (activeDriver) {
        const cRes = await api.get(`/api/drivers/${activeDriver.id}/contacts`);
        setContacts(cRes.data || []);
      }
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load driver dashboard"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    if (lastEvent?.event && ["sensor_reading", "driver_warning", "accident_alert", "simulation_completed"].includes(lastEvent.event)) {
      loadData();
    }
  }, [lastEvent?.receivedAt, loadData]);

  const handleAddContact = async (e) => {
    e.preventDefault();
    if (!driver) return;
    try {
      await api.post(`/api/drivers/${driver.id}/contacts`, {
        ...newContact,
        email: newContact.email || null,
      });
      setNewContact({ name: "", relationship: "Family", phone: "", email: "" });
      notify("Emergency contact added", "success");
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Could not add contact"), "error");
    }
  };

  const handleDeleteContact = async (cid) => {
    if (!driver) return;
    try {
      await api.delete(`/api/drivers/${driver.id}/contacts/${cid}`);
      notify("Emergency contact removed", "info");
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Could not remove contact"), "error");
    }
  };

  if (loading) {
    return <div className="text-sm font-mono text-[#91A1B7] p-8 text-center">Loading driver dashboard…</div>;
  }

  const primaryVehicle = vehicles[0];
  const latestMon = history[0];
  const latestSensor = readings[0];
  const warnings = history.filter((m) => m.warning_message).slice(0, 5);
  const center =
    primaryVehicle?.last_lat != null && primaryVehicle?.last_lng != null
      ? [primaryVehicle.last_lat, primaryVehicle.last_lng]
      : [17.4239, 78.4583];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Driver Safety Dashboard</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Real-time cabin monitoring, MPU6050 telemetry, GPS location & emergency contacts
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/monitoring" className="btn-primary text-xs py-1.5">
            <Camera className="w-4 h-4" /> Open Live Camera
          </Link>
          <Link to="/sensors" className="btn-secondary text-xs py-1.5">
            <Cpu className="w-4 h-4" /> Sensor Monitor
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          title="Drowsiness Status"
          value={latestMon ? latestMon.drowsiness_status.replace(/_/g, " ") : "No Data"}
          subtitle={`EAR: ${latestMon?.ear_avg ?? "—"} | Camera: ${latestMon?.camera_status || "offline"}`}
          icon={Eye}
          accent={latestMon?.drowsiness_status === "normal" ? "teal" : "warning"}
        />
        <MetricCard
          title="Distraction Status"
          value={latestMon ? latestMon.distraction_status.replace(/_/g, " ") : "No Data"}
          subtitle={latestMon?.phone_detected ? "Mobile phone flagged!" : `YOLO: ${latestMon?.yolo_backend || "N/A"}`}
          icon={AlertTriangle}
          accent={latestMon?.phone_detected ? "critical" : "cyan"}
        />
        <MetricCard
          title="Vehicle & ESP32"
          value={primaryVehicle ? primaryVehicle.plate_number : "Unassigned"}
          subtitle={
            primaryVehicle
              ? `${primaryVehicle.make} ${primaryVehicle.model} • ${primaryVehicle.is_connected ? "Online" : "Offline"}${primaryVehicle.sim_mode ? " (SIM)" : ""}`
              : "Register a vehicle"
          }
          icon={Car}
          accent={primaryVehicle?.is_connected ? "teal" : "warning"}
        />
        <MetricCard
          title="Latest Telemetry"
          value={latestSensor ? `${latestSensor.accel_magnitude_g.toFixed(2)} g` : "—"}
          subtitle={
            latestSensor
              ? `Gyro: ${latestSensor.gyro_magnitude_dps.toFixed(1)} dps • ${latestSensor.speed_kmh.toFixed(0)} km/h`
              : "No readings yet"
          }
          icon={Activity}
          accent={latestSensor?.is_anomalous ? "critical" : "cyan"}
        />
      </div>

      {/* Map + Live Chart */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div className="dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <MapPin className="w-4 h-4 text-[#00D9F5]" /> Live GPS Position
            </h3>
            {primaryVehicle && (
              <span className="text-[11px] font-mono text-[#91A1B7] tabular-nums">
                {center[0].toFixed(4)}, {center[1].toFixed(4)}
              </span>
            )}
          </div>
          <EmergencyMap center={center} zoom={13} height="280px" vehicles={vehicles} accidents={accidents} />
        </div>

        <div className="dg-card p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#00D9F5]" /> MPU6050 Telemetry Stream
            </h3>
            {latestSensor?.is_simulated && <StatusBadge value="simulated" />}
          </div>
          <SensorChart readings={readings} height={280} />
        </div>
      </div>

      {/* Warnings + Emergency Contacts + Driving History */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Recent Safety Warnings</h3>
          {warnings.length === 0 ? (
            <p className="text-xs text-[#91A1B7]">No drowsiness or distraction warnings logged.</p>
          ) : (
            <ul className="space-y-2.5">
              {warnings.map((w) => (
                <li key={w.id} className="dg-inset p-2.5 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge value={w.drowsiness_status !== "normal" ? w.drowsiness_status : w.distraction_status} />
                    <span className="text-[10px] font-mono text-[#91A1B7]">
                      {new Date(w.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <p className="text-[#E8F0FA]">{w.warning_message}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA] flex items-center gap-2">
            <Phone className="w-4 h-4 text-[#00D6A0]" /> Emergency Contacts
          </h3>
          <ul className="space-y-2">
            {contacts.map((c) => (
              <li key={c.id} className="dg-inset flex items-center justify-between gap-2 p-2.5 text-xs">
                <div className="min-w-0">
                  <p className="font-semibold text-[#E8F0FA] truncate">
                    {c.name} <span className="text-[#91A1B7] font-normal">({c.relationship})</span>
                  </p>
                  <p className="font-mono text-[#91A1B7] truncate">{c.phone} {c.email ? `• ${c.email}` : ""}</p>
                </div>
                <button type="button" onClick={() => handleDeleteContact(c.id)} className="text-[#91A1B7] hover:text-[#FF4057] p-1" aria-label="Remove contact">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </li>
            ))}
          </ul>
          {driver && (
            <form onSubmit={handleAddContact} className="space-y-2 pt-2 border-t border-[#1D2B3D]">
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="Name" className="input-field py-1.5 text-xs" value={newContact.name} onChange={(e) => setNewContact((s) => ({ ...s, name: e.target.value }))} />
                <input required placeholder="Relation" className="input-field py-1.5 text-xs" value={newContact.relationship} onChange={(e) => setNewContact((s) => ({ ...s, relationship: e.target.value }))} />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input required placeholder="Phone" className="input-field py-1.5 text-xs" value={newContact.phone} onChange={(e) => setNewContact((s) => ({ ...s, phone: e.target.value }))} />
                <input type="email" placeholder="Email (optional)" className="input-field py-1.5 text-xs" value={newContact.email} onChange={(e) => setNewContact((s) => ({ ...s, email: e.target.value }))} />
              </div>
              <button type="submit" className="btn-teal w-full text-xs py-1.5">
                <Plus className="w-3.5 h-3.5" /> Add Contact
              </button>
            </form>
          )}
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">My Incident History</h3>
          {accidents.length === 0 ? (
            <p className="text-xs text-[#91A1B7]">No recorded incidents — safe driving!</p>
          ) : (
            <ul className="space-y-2">
              {accidents.slice(0, 6).map((a) => (
                <li key={a.id} className="dg-inset p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <Link to={`/incidents/${a.id}`} className="font-mono font-semibold text-[#00D9F5] hover:underline">
                      {a.incident_code}
                    </Link>
                    <StatusBadge value={a.status} />
                  </div>
                  <div className="flex items-center justify-between mt-1 text-[#91A1B7]">
                    <span>Severity: <strong className="text-[#E8F0FA] uppercase">{a.severity_level}</strong></span>
                    <span className="font-mono">{new Date(a.detected_at).toLocaleDateString()}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
