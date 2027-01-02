import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Car,
  Copy,
  Eye,
  KeyRound,
  MapPin,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Trash2,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";

const PAGE_SIZE = 8;

const EMPTY_CREATE = {
  plate_number: "",
  make: "",
  model: "",
  year: 2024,
  color: "",
  vehicle_type: "sedan",
  esp32_device_id: "",
  driver_id: "",
  sim_mode: true,
};

export default function VehicleManagementPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const isAdmin = user?.role === "admin";
  const canCreate = isAdmin || user?.role === "driver";

  const [vehicles, setVehicles] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [search, setSearch] = useState("");
  const [connFilter, setConnFilter] = useState("");
  const [modeFilter, setModeFilter] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [addOpen, setAddOpen] = useState(false);
  const [createForm, setCreateForm] = useState(EMPTY_CREATE);
  const [editTarget, setEditTarget] = useState(null);
  const [editForm, setEditForm] = useState({});
  const [detailTarget, setDetailTarget] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [keyModal, setKeyModal] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const [vRes, dRes] = await Promise.all([
        api.get("/api/vehicles"),
        api.get("/api/drivers").catch(() => ({ data: [] })),
      ]);
      setVehicles(vRes.data || []);
      setDrivers(dRes.data || []);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load vehicles"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return vehicles.filter((v) => {
      if (connFilter === "online" && !v.is_connected) return false;
      if (connFilter === "offline" && v.is_connected) return false;
      if (modeFilter === "sim" && !v.sim_mode) return false;
      if (modeFilter === "hardware" && v.sim_mode) return false;
      if (!q) return true;
      return (
        v.plate_number?.toLowerCase().includes(q) ||
        v.make?.toLowerCase().includes(q) ||
        v.model?.toLowerCase().includes(q) ||
        v.esp32_device_id?.toLowerCase().includes(q) ||
        v.driver_name?.toLowerCase().includes(q)
      );
    });
  }, [vehicles, search, connFilter, modeFilter]);

  const paged = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [search, connFilter, modeFilter]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...createForm,
        year: Number(createForm.year),
        driver_id: isAdmin && createForm.driver_id ? Number(createForm.driver_id) : null,
        color: createForm.color || null,
      };
      const res = await api.post("/api/vehicles", payload);
      setAddOpen(false);
      setCreateForm(EMPTY_CREATE);
      setKeyModal({
        title: `Vehicle ${res.data.vehicle.plate_number} Registered`,
        deviceId: res.data.vehicle.esp32_device_id,
        apiKey: res.data.device_api_key,
        warning: res.data.warning,
      });
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to register vehicle"), "error");
    }
  };

  const openEdit = (v) => {
    setEditTarget(v);
    setEditForm({
      plate_number: v.plate_number || "",
      make: v.make || "",
      model: v.model || "",
      year: v.year || 2024,
      color: v.color || "",
      vehicle_type: v.vehicle_type || "sedan",
      driver_id: v.driver_id ? String(v.driver_id) : "",
      sim_mode: Boolean(v.sim_mode),
    });
  };

  const handleEdit = async (e) => {
    e.preventDefault();
    if (!editTarget) return;
    try {
      const payload = {
        ...editForm,
        year: Number(editForm.year),
        driver_id: editForm.driver_id ? Number(editForm.driver_id) : null,
        color: editForm.color || null,
      };
      await api.patch(`/api/vehicles/${editTarget.id}`, payload);
      notify("Vehicle updated", "success");
      setEditTarget(null);
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Update failed"), "error");
    }
  };

  const handleRotateKey = async (v) => {
    try {
      const res = await api.post(`/api/vehicles/${v.id}/rotate-device-key`);
      setKeyModal({
        title: `ESP32 Key Rotated — ${v.plate_number}`,
        deviceId: res.data.esp32_device_id,
        apiKey: res.data.device_api_key,
        warning: res.data.warning,
      });
    } catch (err) {
      notify(getErrorMessage(err, "Key rotation failed"), "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.delete(`/api/vehicles/${deleteTarget.id}`);
      notify("Vehicle deleted", "info");
      setDeleteTarget(null);
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Delete failed"), "error");
    }
  };

  const copyKey = async (val) => {
    try {
      await navigator.clipboard.writeText(val);
      notify("Copied ESP32 API key to clipboard", "success");
    } catch {
      notify("Copy manually from the modal box", "warning");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Vehicle & ESP32 Fleet</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Manage registered vehicles, driver assignments, hardware vs simulation mode & ESP32 API keys
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={loadData} className="btn-secondary text-xs py-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {canCreate && (
            <button type="button" onClick={() => setAddOpen(true)} className="btn-primary text-xs py-1.5">
              <Plus className="w-3.5 h-3.5" /> Add Vehicle
            </button>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="dg-card p-3.5 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-[#91A1B7] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            className="input-field pl-9 py-1.5 text-xs"
            placeholder="Search plate, make, model, ESP32 ID, driver…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="input-field py-1.5 w-auto text-xs" value={connFilter} onChange={(e) => setConnFilter(e.target.value)}>
          <option value="">All Connectivity</option>
          <option value="online">Online</option>
          <option value="offline">Offline</option>
        </select>
        <select className="input-field py-1.5 w-auto text-xs" value={modeFilter} onChange={(e) => setModeFilter(e.target.value)}>
          <option value="">All Modes</option>
          <option value="hardware">Hardware Only</option>
          <option value="sim">Simulated Only</option>
        </select>
        <span className="text-[11px] font-mono text-[#91A1B7]">{filtered.length} vehicles</span>
      </div>

      {/* Table */}
      <div className="dg-card p-4 space-y-3">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-2 pr-3">Vehicle</th>
                <th className="py-2 pr-3">Assigned Driver</th>
                <th className="py-2 pr-3">ESP32 Device ID</th>
                <th className="py-2 pr-3">Mode</th>
                <th className="py-2 pr-3">Connection</th>
                <th className="py-2 pr-3">Speed</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {loading ? (
                <tr><td colSpan={7} className="py-8 text-center text-[#91A1B7]">Loading fleet…</td></tr>
              ) : (
                paged.map((v) => (
                  <tr key={v.id} className="hover:bg-[#131F31]/60 transition">
                    <td className="py-2.5 pr-3">
                      <p className="font-semibold text-[#E8F0FA] flex items-center gap-1.5">
                        <Car className="w-3.5 h-3.5 text-[#00D9F5]" /> {v.plate_number}
                      </p>
                      <p className="text-[11px] text-[#91A1B7]">{v.make} {v.model} ({v.year})</p>
                    </td>
                    <td className="py-2.5 pr-3">
                      <p className="text-[#E8F0FA]">{v.driver_name || "Unassigned"}</p>
                      {v.driver_license && <p className="text-[10px] font-mono text-[#91A1B7]">{v.driver_license}</p>}
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[#00D9F5]">{v.esp32_device_id}</td>
                    <td className="py-2.5 pr-3">
                      {v.sim_mode ? <StatusBadge value="simulated" /> : <StatusBadge value="hardware" />}
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge value={v.is_connected ? "online" : "offline"} />
                    </td>
                    <td className="py-2.5 pr-3 font-mono tabular-nums">
                      {v.last_speed_kmh != null ? `${Math.round(v.last_speed_kmh)} km/h` : "—"}
                    </td>
                    <td className="py-2.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button type="button" onClick={() => setDetailTarget(v)} className="btn-secondary py-1 px-2 text-[11px]" title="View Details">
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        {(isAdmin || user?.role === "driver") && (
                          <button type="button" onClick={() => openEdit(v)} className="btn-secondary py-1 px-2 text-[11px]" title="Edit / Assign">
                            <Pencil className="w-3.5 h-3.5" />
                          </button>
                        )}
                        {isAdmin && (
                          <>
                            <button type="button" onClick={() => handleRotateKey(v)} className="btn-warning py-1 px-2 text-[11px]" title="Rotate ESP32 Key">
                              <KeyRound className="w-3.5 h-3.5" />
                            </button>
                            <button type="button" onClick={() => setDeleteTarget(v)} className="btn-danger py-1 px-2 text-[11px]" title="Delete Vehicle">
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
              {!loading && !paged.length && (
                <tr><td colSpan={7} className="py-8 text-center text-[#91A1B7]">No vehicles match filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <Pagination page={page} pageSize={PAGE_SIZE} total={filtered.length} onChange={setPage} />
      </div>

      {/* Add Vehicle Modal */}
      <Modal open={addOpen} title="Register Vehicle & ESP32 Unit" subtitle="Generates a one-time X-Device-Key for ESP32 REST ingestion." onClose={() => setAddOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[#91A1B7] mb-1">Plate Number</label>
              <input required placeholder="TS09AB1234" className="input-field" value={createForm.plate_number} onChange={(e) => setCreateForm((s) => ({ ...s, plate_number: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">ESP32 Device ID</label>
              <input required placeholder="ESP32-CAR-002" className="input-field font-mono" value={createForm.esp32_device_id} onChange={(e) => setCreateForm((s) => ({ ...s, esp32_device_id: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Make</label>
              <input required placeholder="Hyundai" className="input-field" value={createForm.make} onChange={(e) => setCreateForm((s) => ({ ...s, make: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Model</label>
              <input required placeholder="Creta" className="input-field" value={createForm.model} onChange={(e) => setCreateForm((s) => ({ ...s, model: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Year</label>
              <input required type="number" min="1980" max="2035" className="input-field" value={createForm.year} onChange={(e) => setCreateForm((s) => ({ ...s, year: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Type</label>
              <select className="input-field" value={createForm.vehicle_type} onChange={(e) => setCreateForm((s) => ({ ...s, vehicle_type: e.target.value }))}>
                <option value="sedan">Sedan</option>
                <option value="suv">SUV</option>
                <option value="hatchback">Hatchback</option>
                <option value="van">Van</option>
                <option value="truck">Truck</option>
              </select>
            </div>
          </div>
          {isAdmin && (
            <div>
              <label className="block text-[#91A1B7] mb-1">Assign Driver</label>
              <select className="input-field" value={createForm.driver_id} onChange={(e) => setCreateForm((s) => ({ ...s, driver_id: e.target.value }))}>
                <option value="">— Unassigned —</option>
                {drivers.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.user?.full_name || `Driver #${d.id}`} ({d.license_number})
                  </option>
                ))}
              </select>
            </div>
          )}
          <label className="flex items-center gap-2 text-[#E8F0FA]">
            <input type="checkbox" checked={createForm.sim_mode} onChange={(e) => setCreateForm((s) => ({ ...s, sim_mode: e.target.checked }))} />
            Simulation mode (uncheck only for physical ESP32 hardware)
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAddOpen(false)} className="btn-secondary text-xs">Cancel</button>
            <button type="submit" className="btn-primary text-xs">Register Vehicle</button>
          </div>
        </form>
      </Modal>

      {/* Edit Vehicle Modal */}
      <Modal open={Boolean(editTarget)} title={`Edit Vehicle — ${editTarget?.plate_number || ""}`} onClose={() => setEditTarget(null)}>
        <form onSubmit={handleEdit} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[#91A1B7] mb-1">Plate Number</label>
              <input required className="input-field" value={editForm.plate_number || ""} onChange={(e) => setEditForm((s) => ({ ...s, plate_number: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Year</label>
              <input required type="number" className="input-field" value={editForm.year || 2024} onChange={(e) => setEditForm((s) => ({ ...s, year: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Make</label>
              <input required className="input-field" value={editForm.make || ""} onChange={(e) => setEditForm((s) => ({ ...s, make: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Model</label>
              <input required className="input-field" value={editForm.model || ""} onChange={(e) => setEditForm((s) => ({ ...s, model: e.target.value }))} />
            </div>
          </div>
          {isAdmin && (
            <div>
              <label className="block text-[#91A1B7] mb-1">Assigned Driver</label>
              <select className="input-field" value={editForm.driver_id || ""} onChange={(e) => setEditForm((s) => ({ ...s, driver_id: e.target.value }))}>
                <option value="">— Unassigned —</option>
                {drivers.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.user?.full_name || `Driver #${d.id}`} ({d.license_number})
                  </option>
                ))}
              </select>
            </div>
          )}
          <label className="flex items-center gap-2 text-[#E8F0FA]">
            <input type="checkbox" checked={Boolean(editForm.sim_mode)} onChange={(e) => setEditForm((s) => ({ ...s, sim_mode: e.target.checked }))} />
            Simulation mode enabled
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditTarget(null)} className="btn-secondary text-xs">Cancel</button>
            <button type="submit" className="btn-primary text-xs">Save Changes</button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal open={Boolean(detailTarget)} title={detailTarget?.plate_number || "Vehicle"} subtitle={`${detailTarget?.make || ""} ${detailTarget?.model || ""} • ${detailTarget?.esp32_device_id || ""}`} onClose={() => setDetailTarget(null)}>
        {detailTarget && (
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="dg-inset p-3">
              <p className="text-[10px] font-mono text-[#91A1B7]">CONNECTION</p>
              <div className="mt-1"><StatusBadge value={detailTarget.is_connected ? "online" : "offline"} /></div>
            </div>
            <div className="dg-inset p-3">
              <p className="text-[10px] font-mono text-[#91A1B7]">DATA SOURCE</p>
              <div className="mt-1">{detailTarget.sim_mode ? <StatusBadge value="simulated" /> : <StatusBadge value="hardware" />}</div>
            </div>
            <div className="dg-inset p-3">
              <p className="text-[10px] font-mono text-[#91A1B7]">ASSIGNED DRIVER</p>
              <p className="text-[#E8F0FA] font-semibold mt-1">{detailTarget.driver_name || "Unassigned"}</p>
            </div>
            <div className="dg-inset p-3">
              <p className="text-[10px] font-mono text-[#91A1B7]">LAST SPEED</p>
              <p className="text-[#00D9F5] font-mono font-bold mt-1">{detailTarget.last_speed_kmh ?? 0} km/h</p>
            </div>
            <div className="dg-inset p-3 col-span-2">
              <p className="text-[10px] font-mono text-[#91A1B7] flex items-center gap-1">
                <MapPin className="w-3 h-3 text-[#00D6A0]" /> LAST GPS POSITION
              </p>
              <p className="text-[#E8F0FA] font-mono mt-1">
                {detailTarget.last_lat != null ? `${detailTarget.last_lat.toFixed(5)}, ${detailTarget.last_lng.toFixed(5)}` : "No GPS fix recorded yet"}
              </p>
              <p className="text-[10px] text-[#91A1B7] mt-1">
                Last seen: {detailTarget.last_seen_at ? new Date(detailTarget.last_seen_at).toLocaleString() : "never"}
              </p>
            </div>
          </div>
        )}
      </Modal>

      {/* One-time API Key Modal */}
      <Modal open={Boolean(keyModal)} title={keyModal?.title || "ESP32 Device Key"} subtitle={keyModal?.warning} onClose={() => setKeyModal(null)}>
        {keyModal && (
          <div className="space-y-4 text-xs">
            <div className="dg-inset p-3 space-y-1">
              <p className="text-[10px] font-mono text-[#91A1B7]">ESP32 DEVICE ID</p>
              <p className="font-mono text-[#00D9F5] font-bold">{keyModal.deviceId}</p>
            </div>
            <div className="dg-inset p-3 space-y-1.5 border-[#FFB020]/50">
              <p className="text-[10px] font-mono text-[#FFB020]">ONE-TIME X-DEVICE-KEY</p>
              <div className="flex items-center gap-2">
                <code className="flex-1 bg-[#070B12] px-2.5 py-2 rounded border border-[#1D2B3D] text-[#E8F0FA] break-all">
                  {keyModal.apiKey}
                </code>
                <button type="button" onClick={() => copyKey(keyModal.apiKey)} className="btn-secondary py-2">
                  <Copy className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="flex justify-end">
              <button type="button" onClick={() => setKeyModal(null)} className="btn-primary text-xs">Done</button>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirm */}
      <Modal open={Boolean(deleteTarget)} title="Delete Vehicle?" subtitle={`Permanently remove ${deleteTarget?.plate_number || ""}?`} onClose={() => setDeleteTarget(null)}>
        <div className="flex justify-end gap-2">
          <button type="button" onClick={() => setDeleteTarget(null)} className="btn-secondary text-xs">Cancel</button>
          <button type="button" onClick={handleDelete} className="btn-danger text-xs">Delete Vehicle</button>
        </div>
      </Modal>
    </div>
  );
}
