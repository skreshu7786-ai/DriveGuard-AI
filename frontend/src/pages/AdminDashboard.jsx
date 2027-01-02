import { useCallback, useEffect, useState } from "react";
import { Cpu, Database, KeyRound, Plus, Settings, ShieldCheck, Trash2, Users } from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import StatusBadge from "../components/StatusBadge";

const TABS = [
  { id: "users", label: "Users & Roles", icon: Users },
  { id: "vehicles", label: "Vehicles & ESP32", icon: Cpu },
  { id: "resources", label: "Resources", icon: Database },
  { id: "models", label: "AI Model Status", icon: ShieldCheck },
  { id: "configs", label: "Configs & Retention", icon: Settings },
];

export default function AdminDashboard() {
  const { notify } = useToast();
  const [tab, setTab] = useState("users");
  const [users, setUsers] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [hospitals, setHospitals] = useState([]);
  const [ambulances, setAmbulances] = useState([]);
  const [police, setPolice] = useState([]);
  const [configs, setConfigs] = useState([]);
  const [modelsInfo, setModelsInfo] = useState(null);
  const [configDrafts, setConfigDrafts] = useState({});
  const [retentionResult, setRetentionResult] = useState(null);

  const [newUser, setNewUser] = useState({ full_name: "", email: "", password: "", role: "responder", phone: "" });
  const [newHospital, setNewHospital] = useState({
    name: "", code: "", address: "", latitude: 17.43, longitude: 78.45, phone: "+91-40-", trauma_level: 2, available_beds: 15, total_beds: 50,
  });

  const loadAll = useCallback(async () => {
    try {
      const [uRes, vRes, hRes, aRes, pRes, cRes, mRes] = await Promise.all([
        api.get("/api/admin/users"),
        api.get("/api/vehicles"),
        api.get("/api/resources/hospitals"),
        api.get("/api/resources/ambulances"),
        api.get("/api/resources/police"),
        api.get("/api/admin/configs"),
        api.get("/api/admin/models/status"),
      ]);
      setUsers(uRes.data || []);
      setVehicles(vRes.data || []);
      setHospitals(hRes.data || []);
      setAmbulances(aRes.data || []);
      setPolice(pRes.data || []);
      setConfigs(cRes.data || []);
      const drafts = {};
      (cRes.data || []).forEach((c) => {
        drafts[c.key] = JSON.stringify(c.value_json, null, 2);
      });
      setConfigDrafts(drafts);
      setModelsInfo(mRes.data);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load admin console"), "error");
    }
  }, [notify]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/admin/users", newUser);
      setNewUser({ full_name: "", email: "", password: "", role: "responder", phone: "" });
      notify("User account created", "success");
      loadAll();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to create user"), "error");
    }
  };

  const handleToggleUser = async (u) => {
    try {
      await api.patch(`/api/admin/users/${u.id}`, { is_active: !u.is_active });
      notify(`User ${u.is_active ? "deactivated" : "activated"}`, "info");
      loadAll();
    } catch (err) {
      notify(getErrorMessage(err, "Update failed"), "error");
    }
  };

  const handleRotateKey = async (vid) => {
    try {
      const res = await api.post(`/api/vehicles/${vid}/rotate-device-key`);
      notify(`New ESP32 key generated: ${res.data.device_api_key}`, "warning", 12000);
    } catch (err) {
      notify(getErrorMessage(err, "Key rotation failed"), "error");
    }
  };

  const handleAddHospital = async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/resources/hospitals", {
        ...newHospital,
        latitude: Number(newHospital.latitude),
        longitude: Number(newHospital.longitude),
        trauma_level: Number(newHospital.trauma_level),
        available_beds: Number(newHospital.available_beds),
        total_beds: Number(newHospital.total_beds),
        has_icu: true,
        has_emergency_room: true,
        is_simulated_data: true,
      });
      setNewHospital({ name: "", code: "", address: "", latitude: 17.43, longitude: 78.45, phone: "+91-40-", trauma_level: 2, available_beds: 15, total_beds: 50 });
      notify("Hospital added", "success");
      loadAll();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to add hospital"), "error");
    }
  };

  const handleDeleteHospital = async (hid) => {
    try {
      await api.delete(`/api/resources/hospitals/${hid}`);
      notify("Hospital deleted", "info");
      loadAll();
    } catch (err) {
      notify(getErrorMessage(err, "Delete failed"), "error");
    }
  };

  const handleSaveConfig = async (key) => {
    try {
      const parsed = JSON.parse(configDrafts[key]);
      await api.put(`/api/admin/configs/${key}`, { value_json: parsed });
      notify(`Config '${key}' updated`, "success");
      loadAll();
    } catch (err) {
      notify(`Invalid JSON or update failed: ${getErrorMessage(err)}`, "error");
    }
  };

  const handleRetention = async (dryRun) => {
    try {
      const res = await api.post(`/api/admin/retention/cleanup?dry_run=${dryRun}`);
      setRetentionResult(res.data);
      notify(dryRun ? "Retention dry-run complete" : "Retention cleanup executed", "info");
    } catch (err) {
      notify(getErrorMessage(err, "Retention check failed"), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">System Administration</h2>
        <p className="text-xs text-[#91A1B7] mt-0.5">
          Manage users, vehicles, ESP32 device keys, emergency facilities, AI model evaluation status & thresholds
        </p>
      </div>

      {/* Tab Bar */}
      <div className="flex flex-wrap gap-2 border-b border-[#1D2B3D] pb-3">
        {TABS.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-mono font-medium transition border ${
                tab === t.id
                  ? "bg-[#00D9F5]/15 border-[#00D9F5]/50 text-[#00D9F5]"
                  : "bg-[#101927] border-[#1D2B3D] text-[#91A1B7] hover:text-[#E8F0FA] hover:bg-[#131F31]"
              }`}
            >
              <Icon className="w-3.5 h-3.5" /> {t.label}
            </button>
          );
        })}
      </div>

      {/* USERS */}
      {tab === "users" && (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 text-xs">
          <form onSubmit={handleCreateUser} className="dg-card p-4 space-y-3 h-fit">
            <h3 className="text-sm font-semibold text-[#E8F0FA]">Provision New User</h3>
            <input required placeholder="Full name" className="input-field" value={newUser.full_name} onChange={(e) => setNewUser((s) => ({ ...s, full_name: e.target.value }))} />
            <input required type="email" placeholder="Email" className="input-field" value={newUser.email} onChange={(e) => setNewUser((s) => ({ ...s, email: e.target.value }))} />
            <input required minLength={8} type="password" placeholder="Password (min 8)" className="input-field" value={newUser.password} onChange={(e) => setNewUser((s) => ({ ...s, password: e.target.value }))} />
            <select className="input-field" value={newUser.role} onChange={(e) => setNewUser((s) => ({ ...s, role: e.target.value }))}>
              <option value="driver">Driver</option>
              <option value="responder">Emergency Responder</option>
              <option value="admin">Administrator</option>
            </select>
            <button type="submit" className="btn-primary w-full text-xs"><Plus className="w-3.5 h-3.5" /> Create User</button>
          </form>

          <div className="xl:col-span-2 dg-card p-4 overflow-x-auto">
            <table className="w-full text-left">
              <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
                <tr><th className="py-2">Name</th><th className="py-2">Email</th><th className="py-2">Role</th><th className="py-2">Status</th><th className="py-2">Action</th></tr>
              </thead>
              <tbody className="divide-y divide-[#1D2B3D]/60">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-[#131F31]/60">
                    <td className="py-2.5 font-medium text-[#E8F0FA]">{u.full_name}</td>
                    <td className="py-2.5 text-[#91A1B7]">{u.email}</td>
                    <td className="py-2.5 font-mono uppercase text-[#00D9F5]">{u.role}</td>
                    <td className="py-2.5"><StatusBadge value={u.is_active ? "available" : "unavailable"} label={u.is_active ? "ACTIVE" : "DISABLED"} /></td>
                    <td className="py-2.5">
                      <button type="button" onClick={() => handleToggleUser(u)} className="btn-secondary text-[10px] py-1 px-2">
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* VEHICLES */}
      {tab === "vehicles" && (
        <div className="dg-card p-4 overflow-x-auto text-xs">
          <table className="w-full text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr><th className="py-2">Plate</th><th className="py-2">Vehicle</th><th className="py-2">ESP32 Device ID</th><th className="py-2">Connection</th><th className="py-2">Mode</th><th className="py-2">Key Rotation</th></tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {vehicles.map((v) => (
                <tr key={v.id} className="hover:bg-[#131F31]/60">
                  <td className="py-2.5 font-semibold text-[#E8F0FA]">{v.plate_number}</td>
                  <td className="py-2.5 text-[#91A1B7]">{v.make} {v.model} ({v.year})</td>
                  <td className="py-2.5 font-mono text-[#00D9F5]">{v.esp32_device_id}</td>
                  <td className="py-2.5"><StatusBadge value={v.is_connected ? "online" : "offline"} /></td>
                  <td className="py-2.5">{v.sim_mode ? <StatusBadge value="simulated" /> : <StatusBadge value="hardware" />}</td>
                  <td className="py-2.5">
                    <button type="button" onClick={() => handleRotateKey(v.id)} className="btn-warning text-[10px] py-1 px-2">
                      <KeyRound className="w-3 h-3" /> Rotate Key
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* RESOURCES */}
      {tab === "resources" && (
        <div className="space-y-6 text-xs">
          <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
            <form onSubmit={handleAddHospital} className="dg-card p-4 space-y-2.5">
              <h3 className="text-sm font-semibold text-[#E8F0FA]">Add Hospital (Demo)</h3>
              <input required placeholder="Hospital name" className="input-field" value={newHospital.name} onChange={(e) => setNewHospital((s) => ({ ...s, name: e.target.value }))} />
              <input required placeholder="Unique Code (e.g. HOSP-HYD-09)" className="input-field font-mono" value={newHospital.code} onChange={(e) => setNewHospital((s) => ({ ...s, code: e.target.value }))} />
              <input required placeholder="Address" className="input-field" value={newHospital.address} onChange={(e) => setNewHospital((s) => ({ ...s, address: e.target.value }))} />
              <div className="grid grid-cols-2 gap-2">
                <input required type="number" step="0.0001" placeholder="Lat" className="input-field font-mono" value={newHospital.latitude} onChange={(e) => setNewHospital((s) => ({ ...s, latitude: e.target.value }))} />
                <input required type="number" step="0.0001" placeholder="Lng" className="input-field font-mono" value={newHospital.longitude} onChange={(e) => setNewHospital((s) => ({ ...s, longitude: e.target.value }))} />
              </div>
              <input required placeholder="Phone" className="input-field" value={newHospital.phone} onChange={(e) => setNewHospital((s) => ({ ...s, phone: e.target.value }))} />
              <button type="submit" className="btn-primary w-full text-xs"><Plus className="w-3.5 h-3.5" /> Add Hospital</button>
            </form>

            <div className="xl:col-span-2 dg-card p-4 space-y-3 overflow-x-auto">
              <h3 className="text-sm font-semibold text-[#E8F0FA]">Hospitals ({hospitals.length}) • Ambulances ({ambulances.length}) • Police ({police.length})</h3>
              <table className="w-full text-left">
                <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
                  <tr><th className="py-1.5">Hospital</th><th className="py-1.5">Beds</th><th className="py-1.5">Status</th><th className="py-1.5">Action</th></tr>
                </thead>
                <tbody className="divide-y divide-[#1D2B3D]/60">
                  {hospitals.map((h) => (
                    <tr key={h.id} className="hover:bg-[#131F31]/60">
                      <td className="py-2 font-medium text-[#E8F0FA]">{h.name}</td>
                      <td className="py-2 font-mono tabular-nums">{h.available_beds}/{h.total_beds}</td>
                      <td className="py-2"><StatusBadge value={h.status} /></td>
                      <td className="py-2">
                        <button type="button" onClick={() => handleDeleteHospital(h.id)} className="text-[#FF4057] hover:underline inline-flex items-center gap-1">
                          <Trash2 className="w-3 h-3" /> Remove
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* AI MODELS */}
      {tab === "models" && modelsInfo && (
        <div className="space-y-4 text-xs">
          <div className="p-3.5 rounded-xl bg-[#FFB020]/10 border border-[#FFB020]/40 text-[#FFB020]">
            {modelsInfo.evaluation_report?.disclaimer || "Verify evaluation data sources before claiming real-world accuracy."}
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {Object.entries(modelsInfo.evaluation_report?.models || {}).map(([name, m]) => (
              <div key={name} className="dg-card p-4 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold uppercase text-[#E8F0FA]">{name.replace(/_/g, " ")}</h3>
                  <StatusBadge value={m.is_synthetic_only ? "simulated" : "available"} label={m.is_synthetic_only ? "SYNTHETIC DEMO ONLY" : "REAL DATASET"} />
                </div>
                <p className="text-[#91A1B7]">Framework: <code className="text-[#00D9F5]">{m.framework || "—"}</code> • Data: {m.data_source || "—"}</p>
                {m.test_samples != null && (
                  <div className="grid grid-cols-4 gap-2 text-center pt-1">
                    <div className="dg-inset p-2"><p className="text-[#91A1B7]">Prec</p><p className="font-mono font-bold text-[#E8F0FA]">{m.precision}</p></div>
                    <div className="dg-inset p-2"><p className="text-[#91A1B7]">Recall</p><p className="font-mono font-bold text-[#E8F0FA]">{m.recall}</p></div>
                    <div className="dg-inset p-2"><p className="text-[#91A1B7]">F1</p><p className="font-mono font-bold text-[#E8F0FA]">{m.f1_score}</p></div>
                    <div className="dg-inset p-2"><p className="text-[#91A1B7]">ms/img</p><p className="font-mono font-bold text-[#00D9F5]">{m.avg_inference_ms}</p></div>
                  </div>
                )}
                {m.note && <p className="text-[11px] text-[#FFB020] leading-relaxed pt-1">{m.note}</p>}
              </div>
            ))}
          </div>
          <div className="dg-card p-4">
            <h3 className="text-sm font-semibold text-[#E8F0FA] mb-2">Live Runtime Backends</h3>
            <pre className="text-[11px] font-mono bg-[#070B12] p-3 rounded-lg border border-[#1D2B3D] overflow-x-auto text-[#00D9F5]">
              {JSON.stringify(modelsInfo.runtime_backends, null, 2)}
            </pre>
          </div>
        </div>
      )}

      {/* CONFIGS & RETENTION */}
      {tab === "configs" && (
        <div className="space-y-6 text-xs">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {configs.map((c) => (
              <div key={c.key} className="dg-card p-4 space-y-2.5">
                <h3 className="text-sm font-semibold text-[#00D9F5] font-mono">{c.key}</h3>
                <p className="text-[#91A1B7]">{c.description}</p>
                <textarea
                  rows={7}
                  className="input-field font-mono text-[11px]"
                  value={configDrafts[c.key] || ""}
                  onChange={(e) => setConfigDrafts((d) => ({ ...d, [c.key]: e.target.value }))}
                />
                <button type="button" onClick={() => handleSaveConfig(c.key)} className="btn-primary text-xs">
                  Save {c.key}
                </button>
              </div>
            ))}
          </div>

          <div className="dg-card p-4 space-y-3">
            <h3 className="text-sm font-semibold text-[#E8F0FA]">Privacy Data Retention Cleanup</h3>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => handleRetention(true)} className="btn-secondary text-xs">Preview Eligible Records (Dry Run)</button>
              <button type="button" onClick={() => handleRetention(false)} className="btn-danger text-xs">Execute Cleanup</button>
            </div>
            {retentionResult && (
              <pre className="text-[11px] font-mono bg-[#070B12] p-3 rounded-lg border border-[#1D2B3D] text-[#E8F0FA]">
                {JSON.stringify(retentionResult, null, 2)}
              </pre>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
