import { useCallback, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertOctagon,
  BarChart3,
  Bell,
  Car,
  Check,
  ChevronLeft,
  ChevronRight,
  Cpu,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  ScanFace,
  Settings,
  Siren,
  User,
  Users,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useWebSocket } from "../context/WebSocketContext";
import api from "../services/api";
import StatusBadge from "./StatusBadge";
import Modal from "./Modal";
import SafetyAssist from "./SafetyAssist";

const PAGE_TITLES = {
  "/dashboard": { title: "Command Dashboard", sub: "Fleet telemetry, AI alertness, accidents & live GPS" },
  "/driver": { title: "Driver Safety Dashboard", sub: "Personal vehicle telemetry, cabin safety & contacts" },
  "/monitoring": { title: "AI Driver Monitoring", sub: "Real-time facial landmark EAR, MAR, head pose & fatigue HUD" },
  "/sensors": { title: "IoT Sensor Monitoring", sub: "ESP32 + MPU6050 6-axis IMU, GPS & hardware vs simulation telemetry" },
  "/accidents": { title: "Accident Detection", sub: "Multimodal fusion status, sensor evidence & verification controls" },
  "/map": { title: "GPS Tracking & Routing", sub: "Live Leaflet + OpenStreetMap tracking, route history & geofence alerts" },
  "/emergencies": { title: "Emergency Management", sub: "Live SOS dispatch queue with Acknowledge, Resolve & False Alarm actions" },
  "/responder": { title: "Emergency Management", sub: "Active triage queue, fleet availability & Dijkstra dispatch routing" },
  "/drivers": { title: "Driver Management", sub: "Driver registry, medical consent, emergency contacts & assignments" },
  "/vehicles": { title: "Vehicle Management", sub: "Fleet inventory, ESP32 device keys, connectivity & driver assignment" },
  "/analytics": { title: "Safety Analytics & Reports", sub: "Accident trends, fatigue telemetry, uptime & downloadable CSV reports" },
  "/notifications": { title: "Notification Center", sub: "Alert delivery log & SMTP/SMS/WebSocket gateway honesty panel" },
  "/admin": { title: "System Settings & Admin", sub: "User roles, AI model reports, thresholds & privacy retention" },
};

function navGroupsForRole(role) {
  if (role === "driver") {
    return [
      {
        label: "Core Monitoring",
        items: [
          { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
          { to: "/monitoring", label: "AI Driver Monitoring", icon: ScanFace },
          { to: "/sensors", label: "IoT Monitoring", icon: Cpu },
          { to: "/map", label: "GPS Tracking", icon: MapPin },
        ],
      },
      {
        label: "Safety & Alerts",
        items: [
          { to: "/accidents", label: "Accident Detection", icon: AlertOctagon },
          { to: "/notifications", label: "Notifications", icon: Bell },
        ],
      },
    ];
  }
  const groups = [
    {
      label: "Live Operations",
      items: [
        { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
        { to: "/monitoring", label: "AI Driver Monitoring", icon: ScanFace },
        { to: "/sensors", label: "IoT Monitoring", icon: Cpu },
        { to: "/accidents", label: "Accident Detection", icon: AlertOctagon },
        { to: "/map", label: "GPS Tracking", icon: MapPin },
        { to: "/emergencies", label: "Emergencies", icon: Siren },
        { to: "/service-desk", label: "Service Desk (demo)", icon: Siren },
      ],
    },
    {
      label: "Fleet & Insights",
      items: [
        { to: "/drivers", label: "Driver Management", icon: Users },
        { to: "/vehicles", label: "Vehicle Management", icon: Car },
        { to: "/analytics", label: "Analytics", icon: BarChart3 },
        { to: "/notifications", label: "Notifications", icon: Bell },
      ],
    },
  ];
  if (role === "admin") {
    groups.push({
      label: "Administration",
      items: [{ to: "/admin", label: "System Settings", icon: Settings }],
    });
  }
  return groups;
}

export default function Layout() {
  const { user, logout } = useAuth();
  const { connected, lastEvent } = useWebSocket();
  const navigate = useNavigate();
  const location = useLocation();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [settingsModalOpen, setSettingsModalOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [apiHealthy, setApiHealthy] = useState(null);

  const notifRef = useRef(null);
  const profileRef = useRef(null);

  const groups = navGroupsForRole(user?.role);
  const matchedPath = Object.keys(PAGE_TITLES).find((p) =>
    location.pathname === p || location.pathname.startsWith(`${p}/`)
  );
  const pageInfo = location.pathname.startsWith("/incidents/")
    ? { title: "Incident Detail", sub: "Sensor evidence, severity triage, routing & audit timeline" }
    : PAGE_TITLES[matchedPath] || { title: "DriveGuard AI", sub: "Vehicle Safety Monitoring Platform" };

  const loadHeaderStatus = useCallback(async () => {
    try {
      const [hRes, nRes] = await Promise.all([
        api.get("/api/health").catch(() => null),
        api.get("/api/notifications?limit=12").catch(() => ({ data: [] })),
      ]);
      setApiHealthy(hRes ? hRes.data?.status === "ok" : false);
      setNotifications(nRes.data || []);
    } catch {
      setApiHealthy(false);
    }
  }, []);

  useEffect(() => {
    loadHeaderStatus();
    const id = setInterval(loadHeaderStatus, 30000);
    return () => clearInterval(id);
  }, [loadHeaderStatus]);

  useEffect(() => {
    if (lastEvent?.event && ["accident_alert", "accident_updated", "accident_cancelled", "driver_warning"].includes(lastEvent.event)) {
      loadHeaderStatus();
    }
  }, [lastEvent?.receivedAt, loadHeaderStatus]);

  useEffect(() => {
    const onOutside = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false);
      if (profileRef.current && !profileRef.current.contains(e.target)) setProfileOpen(false);
    };
    document.addEventListener("mousedown", onOutside);
    return () => document.removeEventListener("mousedown", onOutside);
  }, []);

  const unreadCount = notifications.filter((n) => !n.is_read && n.channel === "in_app").length;

  const markRead = async (id) => {
    try {
      await api.post(`/api/notifications/${id}/read`);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch {
      // keep silent in header dropdown
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const initials = (user?.full_name || "DG")
    .split(" ")
    .map((p) => p[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen flex bg-[#070B12] text-[#E8F0FA]">
      {/* Mobile Drawer Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Collapsible Left Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 bg-[#0B1220] border-r border-[#1D2B3D] flex flex-col transition-all duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0 w-64" : "-translate-x-full"
        } ${collapsed ? "lg:w-[74px]" : "lg:w-64"}`}
      >
        {/* Brand */}
        <div className="h-16 px-3.5 border-b border-[#1D2B3D] flex items-center justify-between gap-2 shrink-0">
          <Link to="/dashboard" className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-[#00D9F5]/15 border border-[#00D9F5]/45 flex items-center justify-center shrink-0">
              <Activity className="w-5 h-5 text-[#00D9F5]" />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <p className="text-sm font-bold tracking-wide text-[#E8F0FA] leading-none truncate">
                  DriveGuard <span className="text-[#00D9F5]">AI</span>
                </p>
                <p className="text-[10px] text-[#91A1B7] font-mono uppercase tracking-widest mt-1 truncate">
                  Safety Telemetry
                </p>
              </div>
            )}
          </Link>
          <button
            type="button"
            className="lg:hidden p-1.5 rounded-lg text-[#91A1B7] hover:text-[#E8F0FA] hover:bg-[#131F31]"
            onClick={() => setMobileOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation Groups */}
        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-5">
          {groups.map((group) => (
            <div key={group.label} className="space-y-1">
              {!collapsed && (
                <p className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#62748E]">
                  {group.label}
                </p>
              )}
              {group.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    title={collapsed ? item.label : undefined}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `group flex items-center gap-3 px-2.5 py-2.5 rounded-lg text-xs font-medium transition border ${
                        collapsed ? "justify-center" : ""
                      } ${
                        isActive
                          ? "bg-[#00D9F5]/12 text-[#00D9F5] border-[#00D9F5]/40 shadow-[inset_2px_0_0_#00D9F5]"
                          : "text-[#91A1B7] hover:text-[#E8F0FA] hover:bg-[#101927] border-transparent"
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    {!collapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        {/* Bottom Collapse Toggle & User Summary */}
        <div className="p-2.5 border-t border-[#1D2B3D] space-y-2 shrink-0">
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:flex w-full items-center justify-center gap-2 py-2 rounded-lg text-xs text-[#91A1B7] hover:text-[#00D9F5] hover:bg-[#101927] border border-transparent hover:border-[#1D2B3D] transition"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <><ChevronLeft className="w-4 h-4" /><span>Collapse Rail</span></>}
          </button>

          {!collapsed && (
            <div className="px-2.5 py-2 rounded-lg bg-[#070B12] border border-[#1D2B3D]">
              <p className="text-xs font-semibold text-[#E8F0FA] truncate">{user?.full_name}</p>
              <p className="text-[10px] text-[#91A1B7] truncate font-mono">{user?.email}</p>
              <div className="mt-1.5">
                <StatusBadge value="simulated" label={user?.role} />
              </div>
            </div>
          )}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Navigation Header */}
        <header className="h-16 bg-[#0B1220]/90 backdrop-blur-md border-b border-[#1D2B3D] px-4 lg:px-6 flex items-center justify-between gap-3 sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-[#101927] border border-[#1D2B3D] text-[#E8F0FA]"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-base font-semibold text-[#E8F0FA] truncate leading-tight">
                {pageInfo.title}
              </h1>
              <p className="text-[11px] text-[#91A1B7] hidden md:block truncate">
                {pageInfo.sub}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {/* Live System Connection Indicator */}
            <div
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-mono font-medium border ${
                connected && apiHealthy !== false
                  ? "bg-[#00D6A0]/10 border-[#00D6A0]/40 text-[#00D6A0]"
                  : apiHealthy === false
                  ? "bg-[#FF4057]/12 border-[#FF4057]/45 text-[#FF6B7D]"
                  : "bg-[#FFB020]/10 border-[#FFB020]/40 text-[#FFB020]"
              }`}
              title="Real-time WebSocket stream & backend API health"
            >
              {connected && apiHealthy !== false ? (
                <Wifi className="w-3.5 h-3.5" />
              ) : (
                <WifiOff className="w-3.5 h-3.5" />
              )}
              <span>
                {apiHealthy === false ? "API OFFLINE" : connected ? "LIVE" : "RECONNECTING"}
              </span>
            </div>

            {/* Notification Center Dropdown */}
            <div className="relative" ref={notifRef}>
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  setProfileOpen(false);
                }}
                className="relative p-2 rounded-lg bg-[#101927] border border-[#1D2B3D] hover:border-[#00D9F5]/45 text-[#E8F0FA] transition"
                aria-label="Notification center"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[#FF4057] text-white text-[10px] font-bold flex items-center justify-center">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-[#101927] border border-[#1D2B3D] rounded-xl shadow-2xl overflow-hidden z-50">
                  <div className="px-4 py-3 border-b border-[#1D2B3D] flex items-center justify-between bg-[#0B1220]">
                    <span className="text-xs font-semibold text-[#E8F0FA]">
                      Notification Center ({unreadCount} unread)
                    </span>
                    <Link
                      to="/notifications"
                      onClick={() => setNotifOpen(false)}
                      className="text-[11px] text-[#00D9F5] hover:underline"
                    >
                      View all
                    </Link>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-[#1D2B3D]/70">
                    {notifications.length === 0 ? (
                      <p className="p-4 text-xs text-[#91A1B7] text-center">No recent notifications.</p>
                    ) : (
                      notifications.slice(0, 6).map((n) => (
                        <div key={n.id} className={`p-3 text-xs space-y-1 ${n.is_read ? "opacity-65" : "bg-[#00D9F5]/[0.03]"}`}>
                          <div className="flex items-center justify-between gap-2">
                            <StatusBadge value={n.status} label={`${n.channel}: ${n.status}`} />
                            {!n.is_read && n.channel === "in_app" && (
                              <button
                                type="button"
                                onClick={() => markRead(n.id)}
                                className="text-[10px] text-[#00D9F5] hover:underline inline-flex items-center gap-0.5"
                              >
                                <Check className="w-3 h-3" /> Read
                              </button>
                            )}
                          </div>
                          <p className="text-[#E8F0FA] font-medium truncate">{n.subject}</p>
                          <p className="text-[10px] text-[#91A1B7] font-mono">
                            {new Date(n.created_at).toLocaleString()}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Profile & Settings Menu */}
            <div className="relative" ref={profileRef}>
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((o) => !o);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2 pl-1.5 pr-2.5 py-1 rounded-lg bg-[#101927] border border-[#1D2B3D] hover:border-[#00D9F5]/45 transition"
                aria-label="User profile menu"
              >
                <span className="w-7 h-7 rounded-md bg-[#00D9F5]/15 border border-[#00D9F5]/35 text-[#00D9F5] text-[11px] font-bold flex items-center justify-center">
                  {initials}
                </span>
                <span className="hidden md:inline text-xs font-medium text-[#E8F0FA] max-w-[120px] truncate">
                  {user?.full_name}
                </span>
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-60 bg-[#101927] border border-[#1D2B3D] rounded-xl shadow-2xl overflow-hidden z-50 text-xs">
                  <div className="p-3 bg-[#0B1220] border-b border-[#1D2B3D]">
                    <p className="font-semibold text-[#E8F0FA] truncate">{user?.full_name}</p>
                    <p className="text-[11px] text-[#91A1B7] truncate font-mono">{user?.email}</p>
                    <div className="mt-1.5">
                      <StatusBadge value="online" label={user?.role} />
                    </div>
                  </div>
                  <div className="p-1.5 space-y-0.5">
                    <button
                      type="button"
                      onClick={() => {
                        setProfileOpen(false);
                        setSettingsModalOpen(true);
                      }}
                      className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[#E8F0FA] hover:bg-[#131F31] transition text-left"
                    >
                      <User className="w-3.5 h-3.5 text-[#00D9F5]" /> Account & Connection
                    </button>
                    {user?.role === "admin" && (
                      <Link
                        to="/admin"
                        onClick={() => setProfileOpen(false)}
                        className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[#E8F0FA] hover:bg-[#131F31] transition"
                      >
                        <Settings className="w-3.5 h-3.5 text-[#00D9F5]" /> System Settings
                      </Link>
                    )}
                    <button
                      type="button"
                      onClick={handleLogout}
                      className="w-full flex items-center gap-2 px-3 py-2 rounded-lg text-[#FF6B7D] hover:bg-[#FF4057]/15 transition text-left"
                    >
                      <LogOut className="w-3.5 h-3.5" /> Sign Out
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Main Workspace Surface */}
        <main className="flex-1 dg-grid-bg p-4 lg:p-6 overflow-x-hidden">
          <div className="max-w-[1640px] w-full mx-auto">
            <Outlet />
            <SafetyAssist />
          </div>
        </main>
      </div>

      {/* Account & Diagnostics Modal */}
      <Modal
        open={settingsModalOpen}
        title="User Profile & System Connection"
        subtitle="Active authenticated session and live diagnostics"
        onClose={() => setSettingsModalOpen(false)}
      >
        <div className="space-y-4 text-xs">
          <div className="dg-inset p-3.5 space-y-2">
            <div className="flex justify-between">
              <span className="text-[#91A1B7]">Full Name</span>
              <span className="text-[#E8F0FA] font-medium">{user?.full_name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#91A1B7]">Email</span>
              <span className="text-[#E8F0FA] font-mono">{user?.email}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#91A1B7]">Phone</span>
              <span className="text-[#E8F0FA] font-mono">{user?.phone || "Not set"}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-[#91A1B7]">Role</span>
              <StatusBadge value="simulated" label={user?.role} />
            </div>
          </div>
          <div className="dg-inset p-3.5 space-y-2">
            <div className="flex justify-between items-center">
              <span className="text-[#91A1B7]">Backend API Health</span>
              <StatusBadge
                value={apiHealthy ? "online" : "offline"}
                label={apiHealthy ? "HEALTHY" : "UNREACHABLE"}
              />
            </div>
            <div className="flex justify-between items-center">
              <span className="text-[#91A1B7]">WebSocket Telemetry Stream</span>
              <StatusBadge
                value={connected ? "online" : "busy"}
                label={connected ? "CONNECTED" : "RECONNECTING"}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setSettingsModalOpen(false)} className="btn-secondary text-xs">
              Close
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
