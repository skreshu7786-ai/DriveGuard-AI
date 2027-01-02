import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Eye,
  Pencil,
  Phone,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  UserCheck,
  UserX,
} from "lucide-react";
import api, { getErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import StatusBadge from "../components/StatusBadge";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";

const PAGE_SIZE = 8;

export default function DriverManagementPage() {
  const { user } = useAuth();
  const { notify } = useToast();
  const isAdmin = user?.role === "admin";

  const [drivers, setDrivers] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [addOpen, setAddOpen] = useState(false);
  const [newDriver, setNewDriver] = useState({
    full_name: "",
    email: "",
    password: "",
    phone: "",
    license_number: "",
    blood_group: "O+",
    medical_notes: "",
    status: "active",
    emergency_consent: true,
  });

  const [editTarget, setEditTarget] = useState(null);
  const [editForm, setEditForm] = useState({});

  const [detailTarget, setDetailTarget] = useState(null);
  const [contacts, setContacts] = useState([]);
  const [newContact, setNewContact] = useState({ name: "", relationship: "Family", phone: "", email: "" });

  const [deleteTarget, setDeleteTarget] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const [dRes, vRes] = await Promise.all([api.get("/api/drivers"), api.get("/api/vehicles")]);
      setDrivers(dRes.data || []);
      setVehicles(vRes.data || []);
    } catch (err) {
      notify(getErrorMessage(err, "Failed to load drivers"), "error");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return drivers.filter((d) => {
      if (statusFilter && d.status !== statusFilter) return false;
      if (!q) return true;
      return (
        d.user?.full_name?.toLowerCase().includes(q) ||
        d.user?.email?.toLowerCase().includes(q) ||
        d.license_number?.toLowerCase().includes(q) ||
        d.blood_group?.toLowerCase().includes(q)
      );
    });
  }, [drivers, search, statusFilter]);

  const paged = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  useEffect(() => {
    setPage(1);
  }, [search, statusFilter]);

  const openDetail = async (drv) => {
    setDetailTarget(drv);
    try {
      const res = await api.get(`/api/drivers/${drv.id}/contacts`);
      setContacts(res.data || []);
    } catch {
      setContacts([]);
    }
  };

  const handleAdd = async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/drivers/with-user", {
        ...newDriver,
        phone: newDriver.phone || null,
        blood_group: newDriver.blood_group || null,
        medical_notes: newDriver.medical_notes || null,
      });
      notify("Driver profile and login account created", "success");
      setAddOpen(false);
      setNewDriver({
        full_name: "",
        email: "",
        password: "",
        phone: "",
        license_number: "",
        blood_group: "O+",
        medical_notes: "",
        status: "active",
        emergency_consent: true,
      });
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Failed to create driver"), "error");
    }
  };

  const openEdit = (drv) => {
    setEditTarget(drv);
    setEditForm({
      license_number: drv.license_number || "",
      blood_group: drv.blood_group || "",
      medical_notes: drv.medical_notes || "",
      status: drv.status || "active",
      emergency_consent: Boolean(drv.emergency_consent),
    });
  };

  const handleEditSubmit = async (e) => {
    e.preventDefault();
    if (!editTarget) return;
    try {
      await api.patch(`/api/drivers/${editTarget.id}`, editForm);
      notify("Driver profile updated", "success");
      setEditTarget(null);
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Update failed"), "error");
    }
  };

  const handleToggleStatus = async (drv) => {
    const next = drv.status === "active" ? "inactive" : "active";
    try {
      await api.patch(`/api/drivers/${drv.id}`, { status: next });
      notify(`Driver marked ${next}`, "info");
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Status toggle failed"), "error");
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await api.delete(`/api/drivers/${deleteTarget.id}`);
      notify("Driver deleted (assigned vehicles unassigned safely)", "info");
      setDeleteTarget(null);
      loadData();
    } catch (err) {
      notify(getErrorMessage(err, "Delete failed"), "error");
    }
  };

  const handleAddContact = async (e) => {
    e.preventDefault();
    if (!detailTarget) return;
    try {
      await api.post(`/api/drivers/${detailTarget.id}/contacts`, {
        ...newContact,
        email: newContact.email || null,
      });
      setNewContact({ name: "", relationship: "Family", phone: "", email: "" });
      const res = await api.get(`/api/drivers/${detailTarget.id}/contacts`);
      setContacts(res.data || []);
      notify("Emergency contact added", "success");
    } catch (err) {
      notify(getErrorMessage(err, "Could not add contact"), "error");
    }
  };

  const handleDeleteContact = async (cid) => {
    if (!detailTarget) return;
    try {
      await api.delete(`/api/drivers/${detailTarget.id}/contacts/${cid}`);
      setContacts((prev) => prev.filter((c) => c.id !== cid));
      notify("Emergency contact removed", "info");
    } catch (err) {
      notify(getErrorMessage(err, "Could not remove contact"), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-[#E8F0FA] tracking-tight">Driver Management</h2>
          <p className="text-xs text-[#91A1B7] mt-0.5">
            Search, filter, manage driver profiles, licensing, status, assigned vehicles & emergency contacts
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={loadData} className="btn-secondary text-xs py-1.5">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
          {isAdmin && (
            <button type="button" onClick={() => setAddOpen(true)} className="btn-primary text-xs py-1.5">
              <Plus className="w-3.5 h-3.5" /> Add Driver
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
            placeholder="Search name, email, license, blood group…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="input-field py-1.5 w-auto text-xs"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
          <option value="suspended">Suspended</option>
        </select>
        <span className="text-[11px] font-mono text-[#91A1B7]">{filtered.length} drivers</span>
      </div>

      {/* Table */}
      <div className="dg-card p-4 space-y-3">
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[#91A1B7] font-mono text-[10px] uppercase border-b border-[#1D2B3D]">
              <tr>
                <th className="py-2 pr-3">Driver</th>
                <th className="py-2 pr-3">License</th>
                <th className="py-2 pr-3">Blood</th>
                <th className="py-2 pr-3">Vehicles</th>
                <th className="py-2 pr-3">Consent</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1D2B3D]/60">
              {loading ? (
                <tr><td colSpan={7} className="py-8 text-center text-[#91A1B7]">Loading drivers…</td></tr>
              ) : (
                paged.map((d) => (
                  <tr key={d.id} className="hover:bg-[#131F31]/60 transition">
                    <td className="py-2.5 pr-3">
                      <p className="font-semibold text-[#E8F0FA]">{d.user?.full_name || `Driver #${d.id}`}</p>
                      <p className="text-[11px] text-[#91A1B7]">{d.user?.email || "—"}</p>
                    </td>
                    <td className="py-2.5 pr-3 font-mono text-[#00D9F5]">{d.license_number}</td>
                    <td className="py-2.5 pr-3 font-mono">{d.blood_group || "—"}</td>
                    <td className="py-2.5 pr-3 font-mono">{d.vehicle_count ?? 0}</td>
                    <td className="py-2.5 pr-3">
                      <span className={`font-mono text-[11px] ${d.emergency_consent ? "text-[#00D6A0]" : "text-[#FFB020]"}`}>
                        {d.emergency_consent ? "GRANTED" : "DECLINED"}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3">
                      <StatusBadge
                        value={d.status === "active" ? "available" : "unavailable"}
                        label={d.status.toUpperCase()}
                      />
                    </td>
                    <td className="py-2.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => openDetail(d)}
                          className="btn-secondary py-1 px-2 text-[11px]"
                          title="View Details & Contacts"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        {isAdmin && (
                          <>
                            <button
                              type="button"
                              onClick={() => openEdit(d)}
                              className="btn-secondary py-1 px-2 text-[11px]"
                              title="Edit Driver"
                            >
                              <Pencil className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => handleToggleStatus(d)}
                              className="btn-secondary py-1 px-2 text-[11px]"
                              title={d.status === "active" ? "Deactivate" : "Activate"}
                            >
                              {d.status === "active" ? (
                                <UserX className="w-3.5 h-3.5 text-[#FFB020]" />
                              ) : (
                                <UserCheck className="w-3.5 h-3.5 text-[#00D6A0]" />
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(d)}
                              className="btn-danger py-1 px-2 text-[11px]"
                              title="Delete Driver"
                            >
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
                <tr><td colSpan={7} className="py-8 text-center text-[#91A1B7]">No drivers found.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <Pagination page={page} pageSize={PAGE_SIZE} total={filtered.length} onChange={setPage} />
      </div>

      {/* Add Driver Modal */}
      <Modal
        open={addOpen}
        title="Add New Driver"
        subtitle="Creates both the login user account and driver safety profile."
        onClose={() => setAddOpen(false)}
      >
        <form onSubmit={handleAdd} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[#91A1B7] mb-1">Full Name</label>
              <input required className="input-field" value={newDriver.full_name} onChange={(e) => setNewDriver((s) => ({ ...s, full_name: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Email</label>
              <input required type="email" className="input-field" value={newDriver.email} onChange={(e) => setNewDriver((s) => ({ ...s, email: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Password (min 8 chars)</label>
              <input required minLength={8} type="password" className="input-field" value={newDriver.password} onChange={(e) => setNewDriver((s) => ({ ...s, password: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Phone</label>
              <input className="input-field" value={newDriver.phone} onChange={(e) => setNewDriver((s) => ({ ...s, phone: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">License Number</label>
              <input required className="input-field" value={newDriver.license_number} onChange={(e) => setNewDriver((s) => ({ ...s, license_number: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Blood Group</label>
              <input className="input-field" value={newDriver.blood_group} onChange={(e) => setNewDriver((s) => ({ ...s, blood_group: e.target.value }))} />
            </div>
          </div>
          <div>
            <label className="block text-[#91A1B7] mb-1">Medical Notes</label>
            <textarea rows={2} className="input-field" value={newDriver.medical_notes} onChange={(e) => setNewDriver((s) => ({ ...s, medical_notes: e.target.value }))} />
          </div>
          <label className="flex items-center gap-2 text-[#E8F0FA]">
            <input
              type="checkbox"
              checked={newDriver.emergency_consent}
              onChange={(e) => setNewDriver((s) => ({ ...s, emergency_consent: e.target.checked }))}
            />
            Emergency medical & GPS dispatch consent granted
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAddOpen(false)} className="btn-secondary text-xs">Cancel</button>
            <button type="submit" className="btn-primary text-xs">Create Driver</button>
          </div>
        </form>
      </Modal>

      {/* Edit Driver Modal */}
      <Modal open={Boolean(editTarget)} title={`Edit Driver — ${editTarget?.user?.full_name || ""}`} onClose={() => setEditTarget(null)}>
        <form onSubmit={handleEditSubmit} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[#91A1B7] mb-1">License Number</label>
              <input required className="input-field" value={editForm.license_number || ""} onChange={(e) => setEditForm((s) => ({ ...s, license_number: e.target.value }))} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Blood Group</label>
              <input className="input-field" value={editForm.blood_group || ""} onChange={(e) => setEditForm((s) => ({ ...s, blood_group: e.target.value }))} />
            </div>
          </div>
          <div>
            <label className="block text-[#91A1B7] mb-1">Status</label>
            <select className="input-field" value={editForm.status || "active"} onChange={(e) => setEditForm((s) => ({ ...s, status: e.target.value }))}>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="suspended">Suspended</option>
            </select>
          </div>
          <div>
            <label className="block text-[#91A1B7] mb-1">Medical Notes</label>
            <textarea rows={2} className="input-field" value={editForm.medical_notes || ""} onChange={(e) => setEditForm((s) => ({ ...s, medical_notes: e.target.value }))} />
          </div>
          <label className="flex items-center gap-2 text-[#E8F0FA]">
            <input
              type="checkbox"
              checked={Boolean(editForm.emergency_consent)}
              onChange={(e) => setEditForm((s) => ({ ...s, emergency_consent: e.target.checked }))}
            />
            Emergency consent granted
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditTarget(null)} className="btn-secondary text-xs">Cancel</button>
            <button type="submit" className="btn-primary text-xs">Save Changes</button>
          </div>
        </form>
      </Modal>

      {/* Detail Modal */}
      <Modal
        open={Boolean(detailTarget)}
        title={detailTarget?.user?.full_name || "Driver Profile"}
        subtitle={`${detailTarget?.user?.email || ""} • License: ${detailTarget?.license_number || ""}`}
        maxWidth="max-w-2xl"
        onClose={() => setDetailTarget(null)}
      >
        {detailTarget && (
          <div className="space-y-5 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              <div className="dg-inset p-2.5">
                <p className="text-[10px] font-mono text-[#91A1B7]">STATUS</p>
                <p className="font-mono font-bold text-[#00D6A0] uppercase mt-0.5">{detailTarget.status}</p>
              </div>
              <div className="dg-inset p-2.5">
                <p className="text-[10px] font-mono text-[#91A1B7]">BLOOD GROUP</p>
                <p className="font-mono font-bold text-[#E8F0FA] mt-0.5">{detailTarget.blood_group || "—"}</p>
              </div>
              <div className="dg-inset p-2.5">
                <p className="text-[10px] font-mono text-[#91A1B7]">PHONE</p>
                <p className="font-mono text-[#E8F0FA] mt-0.5 truncate">{detailTarget.user?.phone || "—"}</p>
              </div>
              <div className="dg-inset p-2.5">
                <p className="text-[10px] font-mono text-[#91A1B7]">CONSENT</p>
                <p className="font-mono text-[#00D9F5] mt-0.5">{detailTarget.emergency_consent ? "GRANTED" : "NO"}</p>
              </div>
            </div>

            {detailTarget.medical_notes && (
              <div className="dg-inset p-3">
                <p className="text-[10px] font-mono text-[#91A1B7] mb-1">MEDICAL NOTES</p>
                <p className="text-[#E8F0FA]">{detailTarget.medical_notes}</p>
              </div>
            )}

            <div>
              <p className="text-[11px] font-mono uppercase text-[#91A1B7] mb-2">Assigned Vehicles</p>
              <div className="space-y-1.5">
                {vehicles.filter((v) => v.driver_id === detailTarget.id).map((v) => (
                  <div key={v.id} className="dg-inset p-2.5 flex items-center justify-between">
                    <span>
                      <strong className="text-[#E8F0FA]">{v.plate_number}</strong> — {v.make} {v.model}
                    </span>
                    <span className="font-mono text-[#00D9F5]">{v.esp32_device_id}</span>
                  </div>
                ))}
                {vehicles.filter((v) => v.driver_id === detailTarget.id).length === 0 && (
                  <p className="text-[#91A1B7]">No vehicles currently assigned.</p>
                )}
              </div>
            </div>

            <div className="space-y-2.5">
              <p className="text-[11px] font-mono uppercase text-[#91A1B7] flex items-center gap-1.5">
                <Phone className="w-3.5 h-3.5 text-[#00D6A0]" /> Emergency Contacts ({contacts.length})
              </p>
              <ul className="space-y-1.5">
                {contacts.map((c) => (
                  <li key={c.id} className="dg-inset p-2.5 flex items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold text-[#E8F0FA]">
                        {c.name} <span className="text-[#91A1B7] font-normal">({c.relationship})</span>
                      </p>
                      <p className="text-[#91A1B7] font-mono">{c.phone} {c.email ? `• ${c.email}` : ""}</p>
                    </div>
                    {isAdmin && (
                      <button type="button" onClick={() => handleDeleteContact(c.id)} className="text-[#91A1B7] hover:text-[#FF4057]">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </li>
                ))}
              </ul>
              {isAdmin && (
                <form onSubmit={handleAddContact} className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2">
                  <input required placeholder="Name" className="input-field py-1.5" value={newContact.name} onChange={(e) => setNewContact((s) => ({ ...s, name: e.target.value }))} />
                  <input required placeholder="Relation" className="input-field py-1.5" value={newContact.relationship} onChange={(e) => setNewContact((s) => ({ ...s, relationship: e.target.value }))} />
                  <input required placeholder="Phone" className="input-field py-1.5" value={newContact.phone} onChange={(e) => setNewContact((s) => ({ ...s, phone: e.target.value }))} />
                  <button type="submit" className="btn-teal py-1.5 text-xs"><Plus className="w-3.5 h-3.5" /> Add</button>
                </form>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirm */}
      <Modal
        open={Boolean(deleteTarget)}
        title="Delete Driver Profile?"
        subtitle={`Removes ${deleteTarget?.user?.full_name || ""}. Assigned vehicles will be unassigned safely.`}
        onClose={() => setDeleteTarget(null)}
      >
        <div className="flex justify-end gap-2">
          <button type="button" onClick={() => setDeleteTarget(null)} className="btn-secondary text-xs">Cancel</button>
          <button type="button" onClick={handleDelete} className="btn-danger text-xs">Delete Driver</button>
        </div>
      </Modal>
    </div>
  );
}
