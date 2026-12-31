import { useEffect } from "react";
import {
  Circle,
  CircleMarker,
  MapContainer,
  Polyline,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";

function Recenter({ center, zoom }) {
  const map = useMap();
  useEffect(() => {
    if (center && Number.isFinite(center[0]) && Number.isFinite(center[1])) {
      map.setView(center, zoom || map.getZoom());
    }
  }, [center?.[0], center?.[1], zoom, map]);
  return null;
}

export default function EmergencyMap({
  center = [17.4239, 78.4583],
  zoom = 12,
  height = "460px",
  accidents = [],
  hospitals = [],
  ambulances = [],
  policeStations = [],
  vehicles = [],
  selectedVehicleId = null,
  routeHistory = [],
  geofences = [],
  routes = [],
  roadEdges = [],
  showRoadGraph = false,
  onSelectAccident,
  onSelectVehicle,
}) {
  return (
    <div className="rounded-xl overflow-hidden border border-[#1D2B3D] relative bg-[#0B1220]" style={{ height }}>
      <MapContainer center={center} zoom={zoom} style={{ height: "100%", width: "100%" }} scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Recenter center={center} zoom={zoom} />

        {/* Geofence Operational Zones */}
        {geofences
          .filter((z) => z.enabled !== false)
          .map((z) => (
            <Circle
              key={`geo-${z.id}`}
              center={[z.latitude, z.longitude]}
              radius={Number(z.radius_km) * 1000}
              pathOptions={{
                color: "#00D9F5",
                weight: 1.5,
                opacity: 0.55,
                fillColor: "#00D9F5",
                fillOpacity: 0.05,
                dashArray: "6,6",
              }}
            >
              <Tooltip sticky>Geofence: {z.name} ({z.radius_km} km)</Tooltip>
            </Circle>
          ))}

        {/* Optional local road network graph overlay */}
        {showRoadGraph &&
          roadEdges.map((edge, idx) => (
            <Polyline
              key={`edge-${idx}`}
              positions={edge.coords}
              pathOptions={{ color: "#00D9F5", weight: 1.2, opacity: 0.25, dashArray: "3,5" }}
            />
          ))}

        {/* Selected Vehicle Route History Polyline */}
        {routeHistory.length >= 2 && (
          <Polyline
            positions={routeHistory}
            pathOptions={{ color: "#00D6A0", weight: 3.5, opacity: 0.85, dashArray: "6,4" }}
          >
            <Popup>
              <div className="text-xs space-y-0.5">
                <p className="font-bold text-[#00D6A0]">GPS Route History</p>
                <p>{routeHistory.length} persisted telemetry points</p>
              </div>
            </Popup>
          </Polyline>
        )}

        {/* Computed emergency routes */}
        {routes.map((r, idx) => {
          const isAmb = r.resource_type === "ambulance";
          const isPol = r.resource_type === "police";
          const color = isAmb ? "#00D9F5" : isPol ? "#FFB020" : "#00D6A0";
          return (
            <Polyline
              key={`route-${r.id || idx}`}
              positions={r.polyline_json || []}
              pathOptions={{ color, weight: 4.5, opacity: 0.92 }}
            >
              <Popup>
                <div className="text-xs space-y-1">
                  <p className="font-bold uppercase text-[#00D9F5]">{r.resource_type} Route</p>
                  <p>Engine: {r.routing_engine}</p>
                  <p>Distance: {r.distance_km} km</p>
                  <p>Est. Time: {r.estimated_time_min} min (non-live traffic)</p>
                </div>
              </Popup>
            </Polyline>
          );
        })}

        {/* Vehicles */}
        {vehicles
          .filter((v) => v.last_lat != null && v.last_lng != null)
          .map((v) => {
            const isSelected = selectedVehicleId != null && Number(selectedVehicleId) === Number(v.id);
            return (
              <CircleMarker
                key={`veh-${v.id}`}
                center={[v.last_lat, v.last_lng]}
                radius={isSelected ? 10 : 7}
                pathOptions={{
                  color: isSelected ? "#FFFFFF" : "#00D9F5",
                  fillColor: v.is_connected ? "#00D9F5" : "#FFB020",
                  fillOpacity: 0.95,
                  weight: isSelected ? 3 : 2,
                }}
                eventHandlers={onSelectVehicle ? { click: () => onSelectVehicle(v) } : undefined}
              >
                <Tooltip direction="top">
                  {v.plate_number} ({v.is_connected ? "Online" : "Offline"})
                </Tooltip>
                <Popup>
                  <div className="text-xs space-y-0.5">
                    <p className="font-bold text-[#00D9F5]">{v.plate_number}</p>
                    <p>{v.make} {v.model}</p>
                    <p className="font-mono">ESP32: {v.esp32_device_id}</p>
                    <p>Speed: {v.last_speed_kmh ?? 0} km/h</p>
                    <p>Status: {v.is_connected ? "ONLINE" : "OFFLINE"}</p>
                    <p>Source: {v.sim_mode ? "SIMULATED" : "HARDWARE"}</p>
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}

        {/* Hospitals */}
        {hospitals.map((h) => (
          <CircleMarker
            key={`hosp-${h.id}`}
            center={[h.latitude, h.longitude]}
            radius={8}
            pathOptions={{
              color: h.status === "available" ? "#00D6A0" : h.status === "busy" ? "#FFB020" : "#91A1B7",
              fillColor: h.status === "available" ? "#00D6A0" : h.status === "busy" ? "#FFB020" : "#62748E",
              fillOpacity: 0.85,
              weight: 2,
            }}
          >
            <Tooltip direction="top">Hospital: {h.name}</Tooltip>
            <Popup>
              <div className="text-xs space-y-0.5">
                <p className="font-bold text-[#00D6A0]">{h.name}</p>
                <p>Status: {h.status.toUpperCase()} | Beds: {h.available_beds}/{h.total_beds}</p>
                <p>Trauma L{h.trauma_level} | ICU: {h.has_icu ? "Yes" : "No"}</p>
                <p>Phone: {h.phone}</p>
                {h.distance_km != null && <p>Haversine: {h.distance_km} km</p>}
              </div>
            </Popup>
          </CircleMarker>
        ))}

        {/* Ambulances */}
        {ambulances.map((a) => (
          <CircleMarker
            key={`amb-${a.id}`}
            center={[a.latitude, a.longitude]}
            radius={7}
            pathOptions={{
              color: a.status === "available" ? "#00D9F5" : "#FFB020",
              fillColor: a.status === "available" ? "#00D9F5" : "#FFB020",
              fillOpacity: 0.9,
              weight: 2,
            }}
          >
            <Tooltip direction="top">Ambulance: {a.call_sign}</Tooltip>
            <Popup>
              <div className="text-xs space-y-0.5">
                <p className="font-bold text-[#00D9F5]">{a.call_sign} ({a.ambulance_type.toUpperCase()})</p>
                <p>Status: {a.status}</p>
                <p>Team: {a.paramedic_team || "EMT Crew"}</p>
                <p>Phone: {a.phone}</p>
                {a.distance_km != null && <p>Distance: {a.distance_km} km</p>}
              </div>
            </Popup>
          </CircleMarker>
        ))}

        {/* Police Stations */}
        {policeStations.map((p) => (
          <CircleMarker
            key={`pol-${p.id}`}
            center={[p.latitude, p.longitude]}
            radius={7}
            pathOptions={{
              color: p.status === "available" ? "#FFB020" : "#62748E",
              fillColor: p.status === "available" ? "#FFB020" : "#62748E",
              fillOpacity: 0.85,
              weight: 2,
            }}
          >
            <Tooltip direction="top">Police: {p.name}</Tooltip>
            <Popup>
              <div className="text-xs space-y-0.5">
                <p className="font-bold text-[#FFB020]">{p.name}</p>
                <p>Status: {p.status} | Units: {p.units_available}</p>
                <p>Phone: {p.phone}</p>
                {p.distance_km != null && <p>Distance: {p.distance_km} km</p>}
              </div>
            </Popup>
          </CircleMarker>
        ))}

        {/* Accidents */}
        {accidents.map((acc) => {
          const color =
            acc.status === "false_alarm"
              ? "#62748E"
              : acc.severity_level === "high"
              ? "#FF4057"
              : acc.severity_level === "medium"
              ? "#FFB020"
              : "#00D6A0";
          return (
            <CircleMarker
              key={`acc-${acc.id}`}
              center={[acc.latitude, acc.longitude]}
              radius={11}
              pathOptions={{ color: "#FFFFFF", fillColor: color, fillOpacity: 0.95, weight: 2.5 }}
              eventHandlers={onSelectAccident ? { click: () => onSelectAccident(acc) } : undefined}
            >
              <Tooltip direction="top">
                {acc.incident_code} ({acc.severity_level.toUpperCase()})
              </Tooltip>
              <Popup>
                <div className="text-xs space-y-1">
                  <p className="font-bold text-[#FF4057]">{acc.incident_code}</p>
                  <p>Status: {acc.status.replace(/_/g, " ")}</p>
                  <p>Severity: {acc.severity_level.toUpperCase()} ({acc.severity_score}/100)</p>
                  <p>Confidence: {Math.round(acc.accident_confidence * 100)}%</p>
                  {acc.is_simulated && <p className="text-[#00D9F5] font-semibold">[SIMULATED]</p>}
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>

      {/* Compact Dark Legend */}
      <div className="absolute bottom-3 left-3 z-[400] bg-[#070B12]/90 backdrop-blur border border-[#1D2B3D] rounded-lg px-2.5 py-1.5 flex flex-wrap gap-3 text-[10px] font-mono text-[#E8F0FA]">
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#FF4057] border border-white" /> Incident
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#00D9F5]" /> Vehicle / Amb
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#00D6A0]" /> Hospital
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-full bg-[#FFB020]" /> Police
        </span>
      </div>
    </div>
  );
}
