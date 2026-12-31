import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Car,
  Filter,
  Navigation,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useWebSocket } from "../context/WebSocketContext";
import EmergencyMap from "../components/EmergencyMap";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";

export default function MapResourcesPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const { lastEvent } = useWebSocket();
  const canEditGeofence = user?.role === "admin" || user?.role === "responder";

  const [lat, setLat] = useState(17.4239);
  const [lng, setLng] = useState(78.4583);
  const [radius, setRadius] = useState(15);
  const [resType, setResType] = useState("all");
  const [availOnly, setAvailOnly] = useState(false);
  const [showGraph, setShowGraph] = useState(true);
  const [weightType, setWeightType] = useState("travel_time_min");

  const [vehicles, setVehicles] = useState([]);
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [routeHistory, setRouteHistory] = useState([]);
  const [geofences, setGeofences] = useState([]);
  const [geofenceAlerts, setGeofenceAlerts] = useState([]);

  const [nearby, setNearby] = useState({ hospitals: [], ambulances: [], police_stations: [] });
  const [roadEdges, setRoadEdges] = useState([]);
  const [previewRoutes, setPreviewRoutes] = useState([]);

  const [geoModalOpen, setGeoModalOpen] = useState(false);
  const [newZone, setNewZone] = useState({
    id: "",
    name: "",
    latitude: 17.4239,
    longitude: 78.4583,
    radius_km: 12,
    enabled: true,
  });

  const loadGeofencesAndVehicles = useCallback(async () => {
    try {
      const [vRes, gRes] = await Promise.all([
        api.get("/api/vehicles"),
        api.get("/api/routing/geofences"),
      ]);
      const vList = vRes.data || [];
      setVehicles(vList);
      setGeofences(gRes.data.zones || []);
      setGeofenceAlerts(gRes.data.alerts || []);
      if (vList[0] && !selectedVehicleId) {
        setSelectedVehicleId(String(vList[0].id));
      }
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load GPS fleet & geofences"), "error");
    }
  }, [notify, selectedVehicleId]);

  const loadRouteHistory = useCallback(async (vid) => {
    if (!vid) {
      setRouteHistory([]);
      return;
    }
    try {
      const res = await api.get(`/api/sensors/readings?vehicle_id=${vid}&limit=80`);
      const pts = (res.data || [])
        .filter((r) => r.latitude != null && r.longitude != null)
        .reverse()
        .map((r) => [r.latitude, r.longitude]);
      setRouteHistory(pts);
    } catch {
      setRouteHistory([]);
    }
  }, []);

  const searchNearby = useCallback(async () => {
    try {
      const res = await api.get("/api/resources/nearby", {
        params: {
          latitude: lat,
          longitude: lng,
          max_distance_km: radius,
          resource_type: resType,
          available_only: availOnly,
        },
      });
      setNearby(res.data);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to search nearby resources"), "error");
    }
  }, [lat, lng, radius, resType, availOnly, notify]);

  useEffect(() => {
    loadGeofencesAndVehicles();
    searchNearby();
    api
      .get("/api/routing/graph")
      .then((res) => setRoadEdges(res.data.edges || []))
      .catch(() => {});
  }, [loadGeofencesAndVehicles, searchNearby]);

  useEffect(() => {
    loadRouteHistory(selectedVehicleId);
  }, [selectedVehicleId, loadRouteHistory]);

  useEffect(() => {
    if (lastEvent?.event === "sensor_reading" || lastEvent?.event === "simulation_completed") {
      loadGeofencesAndVehicles();
      loadRouteHistory(selectedVehicleId);
    }
  }, [lastEvent?.receivedAt, loadGeofencesAndVehicles, loadRouteHistory, selectedVehicleId]);

  const handleSelectVehicle = (veh) => {
    setSelectedVehicleId(String(veh.id));
    if (veh.last_lat != null && veh.last_lng != null) {
      setLat(Number(veh.last_lat.toFixed(4)));
      setLng(Number(veh.last_lng.toFixed(4)));
    }
  };

  const handlePreviewRoute = async (destLat, destLng, type) => {
    try {
      const res = await api.get("/api/routing/preview", {
        params: {
          origin_lat: lat,
          origin_lng: lng,
          dest_lat: destLat,
          dest_lng: destLng,
          edge_weight_type: weightType,
        },
      });
      setPreviewRoutes([{ ...res.data, resource_type: type, id: "preview" }]);
      notify(
        `Dijkstra route: ${res.data.distance_km} km, est. ${res.data.estimated_time_min} min (non-live traffic)`,
        "info"
      );
    } catch (err) {
      notify(getErrorMessage(err, "Route preview failed"), "error");
    }
  };

  const handleSaveZone = async (e) => {
    e.preventDefault();
    const id = newZone.id.trim() || `zone-${Date.now()}`;
    const updated = [
      ...geofences,
      {
        ...newZone,
        id,
        latitude: Number(newZone.latitude),
        longitude: Number(newZone.longitude),
        radius_km: Number(newZone.radius_km),
      },
    ];
    try {
      await api.put("/api/routing/geofences", { zones: updated });
      notify("Geofence zone saved", "success");
      setGeoModalOpen(false);
      setNewZone({ id: "", name: "", latitude: lat, longitude: lng, radius_km: 12, enabled: true });
      loadGeofencesAndVehicles();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to update geofences"), "error");
    }
  };

  const handleDeleteZone = async (zoneId) => {
    const updated = geofences.filter((z) => z.id !== zoneId);
    try {
      await api.put("/api/routing/geofences", { zones: updated });
      notify("Geofence zone removed", "info");
      loadGeofencesAndVehicles();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to remove zone"), "error");
    }
  };

  const selectedVeh = vehicles.find((v) => String(v.id) === String(selectedVehicleId));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">GPS Fleet Tracking & Geofencing</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Live vehicle coordinates, persisted route history, geofence breach alerts & Dijkstra emergency routing
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-xs text-[#91A1B7] cursor-pointer px-2.5 py-1.5 rounded-lg border border-[#1D2B3D] bg-[#101927]">
            <input type="checkbox" checked={showGraph} onChange={(e) => setShowGraph(e.target.checked)} />
            Road Graph Overlay
          </label>
          <button
            type="button"
            onClick={() => {
              loadGeofencesAndVehicles();
              searchNearby();
              loadRouteHistory(selectedVehicleId);
            }}
            className="btn-secondary text-xs py-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {canEditGeofence && (
            <button type="button" onClick={() => setGeoModalOpen(true)} className="btn-primary text-xs py-1.5">
              <Plus className="w-3.5 h-3.5" /> Add Geofence
            </button>
          )}
        </div>
      </div>

      {/* Geofence Breach Alerts Banner */}
      {geofenceAlerts.length > 0 ? (
        <div className="dg-card dg-card-critical p-3.5 space-y-2">
          <p className="text-xs font-mono font-bold text-[#FF4057] uppercase tracking-wider flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" /> {geofenceAlerts.length} Geofence Breach Alert{geofenceAlerts.length > 1 ? "s" : ""}
          </p>
          <div className="flex flex-wrap gap-2 text-xs">
            {geofenceAlerts.map((al) => (
              <span key={al.vehicle_id} className="px-2.5 py-1 rounded bg-[#FF4057]/15 border border-[#FF4057]/40 text-[#E8F0FA] font-mono">
                {al.plate_number}: {al.breach_km} km outside {al.nearest_zone}
              </span>
            ))}
          </div>
        </div>
      ) : (
        <div className="dg-card p-3 flex items-center gap-2.5 text-xs border-[#00D6A0]/35">
          <ShieldCheck className="w-4 h-4 text-[#00D6A0] shrink-0" />
          <span className="text-[#00D6A0] font-mono font-semibold">ALL MONITORED VEHICLES WITHIN ACTIVE GEOFENCES</span>
          <span className="text-[#91A1B7]">({geofences.filter((z) => z.enabled !== false).length} active zones)</span>
        </div>
      )}

      {/* Vehicle Selector + Filter Bar */}
      <div className="dg-card p-4 flex flex-wrap items-end gap-3 text-xs">
        <div className="min-w-[200px]">
          <label className="block text-[#91A1B7] mb-1">Track Vehicle (Route History)</label>
          <select
            className="input-field py-1.5"
            value={selectedVehicleId}
            onChange={(e) => {
              const v = vehicles.find((x) => String(x.id) === e.target.value);
              if (v) handleSelectVehicle(v);
              else setSelectedVehicleId("");
            }}
          >
            <option value="">— All Vehicles —</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.plate_number} • {v.is_connected ? "ONLINE" : "OFFLINE"}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[#91A1B7] mb-1">Center Lat</label>
          <input type="number" step="0.0001" className="input-field py-1.5 w-28 font-mono" value={lat} onChange={(e) => setLat(Number(e.target.value))} />
        </div>
        <div>
          <label className="block text-[#91A1B7] mb-1">Center Lng</label>
          <input type="number" step="0.0001" className="input-field py-1.5 w-28 font-mono" value={lng} onChange={(e) => setLng(Number(e.target.value))} />
        </div>
        <div>
          <label className="block text-[#91A1B7] mb-1">Radius (km)</label>
          <input type="number" min="1" max="100" className="input-field py-1.5 w-20 font-mono" value={radius} onChange={(e) => setRadius(Number(e.target.value))} />
        </div>
        <div>
          <label className="block text-[#91A1B7] mb-1">Resource Type</label>
          <select className="input-field py-1.5 w-32" value={resType} onChange={(e) => setResType(e.target.value)}>
            <option value="all">All Types</option>
            <option value="hospital">Hospitals</option>
            <option value="ambulance">Ambulances</option>
            <option value="police">Police</option>
          </select>
        </div>
        <div>
          <label className="block text-[#91A1B7] mb-1">Route Weight</label>
          <select className="input-field py-1.5 w-36" value={weightType} onChange={(e) => setWeightType(e.target.value)}>
            <option value="travel_time_min">Travel Time (min)</option>
            <option value="distance_km">Distance (km)</option>
          </select>
        </div>
        <label className="flex items-center gap-1.5 py-2 text-[#91A1B7] cursor-pointer">
          <input type="checkbox" checked={availOnly} onChange={(e) => setAvailOnly(e.target.checked)} />
          <Filter className="w-3.5 h-3.5" /> Available Only
        </label>
        <button type="button" onClick={searchNearby} className="btn-primary py-1.5 text-xs">
          <Search className="w-3.5 h-3.5" /> Search
        </button>
      </div>

      {/* Main Map + Active Geofences Sidebar */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        <div className="xl:col-span-9 dg-card p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 font-mono text-[#91A1B7]">
              <Car className="w-4 h-4 text-[#00D9F5]" />
              {selectedVeh ? (
                <span>
                  <strong className="text-[#E8F0FA]">{selectedVeh.plate_number}</strong> • GPS:{" "}
                  {selectedVeh.last_lat != null ? `${selectedVeh.last_lat.toFixed(4)}, ${selectedVeh.last_lng.toFixed(4)}` : "No Fix"} •{" "}
                  <span className="text-[#00D6A0]">{routeHistory.length} route pts</span>
                </span>
              ) : (
                <span>Showing all fleet vehicles</span>
              )}
            </div>
            {selectedVeh && <StatusBadge value={selectedVeh.is_connected ? "online" : "offline"} />}
          </div>
          <EmergencyMap
            center={[lat, lng]}
            zoom={12}
            height="540px"
            vehicles={vehicles}
            selectedVehicleId={selectedVehicleId}
            routeHistory={routeHistory}
            geofences={geofences}
            hospitals={nearby.hospitals}
            ambulances={nearby.ambulances}
            policeStations={nearby.police_stations}
            routes={previewRoutes}
            roadEdges={roadEdges}
            showRoadGraph={showGraph}
            onSelectVehicle={handleSelectVehicle}
          />
          {previewRoutes[0] && (
            <p className="text-[11px] font-mono text-[#FFB020]">{previewRoutes[0].disclaimer}</p>
          )}
        </div>

        <div className="xl:col-span-3 dg-card p-4 space-y-3 text-xs">
          <h3 className="text-sm font-semibold text-[#E8F0FA]">Geofence Zones ({geofences.length})</h3>
          <ul className="space-y-2 max-h-[480px] overflow-y-auto pr-1">
            {geofences.map((z) => (
              <li key={z.id} className="dg-inset p-3 space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-semibold text-[#00D9F5]">{z.name}</p>
                  {canEditGeofence && (
                    <button
                      type="button"
                      onClick={() => handleDeleteZone(z.id)}
                      className="text-[#91A1B7] hover:text-[#FF4057]"
                      title="Delete zone"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
                <p className="font-mono text-[11px] text-[#91A1B7]">
                  {Number(z.latitude).toFixed(4)}, {Number(z.longitude).toFixed(4)}
                </p>
                <p className="font-mono text-[11px] text-[#E8F0FA]">
                  Radius: {z.radius_km} km • {z.enabled === false ? "DISABLED" : "ACTIVE"}
                </p>
              </li>
            ))}
            {!geofences.length && (
              <li className="text-[#91A1B7] text-center py-6">No geofences configured yet.</li>
            )}
          </ul>
        </div>
      </div>

      {/* Nearby Emergency Resources */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 text-xs">
        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#00D6A0]">Hospitals ({nearby.hospitals.length})</h3>
          <ul className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {nearby.hospitals.map((h) => (
              <li key={h.id} className="dg-inset p-2.5 space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-semibold text-[#E8F0FA]">{h.name}</p>
                  <StatusBadge value={h.status} />
                </div>
                <p className="text-[#91A1B7] font-mono">
                  {h.distance_km} km • Beds {h.available_beds}/{h.total_beds} • L{h.trauma_level}
                </p>
                <div className="flex items-center justify-between">
                  <span className="text-[#91A1B7]">{h.phone}</span>
                  <button type="button" onClick={() => handlePreviewRoute(h.latitude, h.longitude, "hospital")} className="text-[#00D9F5] hover:underline flex items-center gap-1 font-mono">
                    <Navigation className="w-3 h-3" /> Route
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#00D9F5]">Ambulances ({nearby.ambulances.length})</h3>
          <ul className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {nearby.ambulances.map((a) => (
              <li key={a.id} className="dg-inset p-2.5 space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-semibold text-[#E8F0FA]">{a.call_sign} ({a.ambulance_type.toUpperCase()})</p>
                  <StatusBadge value={a.status} />
                </div>
                <p className="text-[#91A1B7]">{a.distance_km} km • {a.paramedic_team}</p>
                <div className="flex items-center justify-between">
                  <span className="text-[#91A1B7]">{a.phone}</span>
                  <button type="button" onClick={() => handlePreviewRoute(a.latitude, a.longitude, "ambulance")} className="text-[#00D9F5] hover:underline flex items-center gap-1 font-mono">
                    <Navigation className="w-3 h-3" /> Route
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </div>

        <div className="dg-card p-4 space-y-3">
          <h3 className="text-sm font-semibold text-[#FFB020]">Police Stations ({nearby.police_stations.length})</h3>
          <ul className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {nearby.police_stations.map((p) => (
              <li key={p.id} className="dg-inset p-2.5 space-y-1">
                <div className="flex items-start justify-between gap-2">
                  <p className="font-semibold text-[#E8F0FA]">{p.name}</p>
                  <StatusBadge value={p.status} />
                </div>
                <p className="text-[#91A1B7] font-mono">{p.distance_km} km • Units: {p.units_available}</p>
                <div className="flex items-center justify-between">
                  <span className="text-[#91A1B7]">{p.phone}</span>
                  <button type="button" onClick={() => handlePreviewRoute(p.latitude, p.longitude, "police")} className="text-[#00D9F5] hover:underline flex items-center gap-1 font-mono">
                    <Navigation className="w-3 h-3" /> Route
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* Add Geofence Modal */}
      <Modal open={geoModalOpen} title="Add Circular Geofence Zone" subtitle="Vehicles outside all active zones trigger breach alerts." onClose={() => setGeoModalOpen(false)}>
        <form onSubmit={handleSaveZone} className="space-y-3 text-xs">
          <div>
            <label className="block text-[#91A1B7] mb-1">Zone Name</label>
            <input required placeholder="e.g., Gachibowli Corridor" className="input-field" value={newZone.name} onChange={(e) => setNewZone((s) => ({ ...s, name: e.target.value }))} />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="block text-[#91A1B7] mb-1">Lat</label>
              <input required type="number" step="0.0001" className="input-field font-mono" value={newZone.latitude} onChange={(e) => setNewZone((s) => ({ ...s, latitude: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Lng</label>
              <input required type="number" step="0.0001" className="input-field font-mono" value={newZone.longitude} onChange={(e) => setNewZone((s) => ({ ...s, longitude: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Radius (km)</label>
              <input required type="number" min="0.5" max="200" step="0.5" className="input-field font-mono" value={newZone.radius_km} onChange={(e) => setNewZone((s) => ({ ...s, radius_km: e.target.value }))} />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setGeoModalOpen(false)} className="btn-secondary text-xs">Cancel</button>
            <button type="submit" className="btn-primary text-xs">Save Geofence</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
