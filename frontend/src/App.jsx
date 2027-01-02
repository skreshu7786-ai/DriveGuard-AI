import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import DashboardPage from "./pages/DashboardPage";
import DriverDashboard from "./pages/DriverDashboard";
import ServiceDesk from "./pages/ServiceDesk";
import CameraConsent from "./components/CameraConsent";
import DriverMonitoringPage from "./pages/DriverMonitoringPage";
import IoTSensorsPage from "./pages/IoTSensorsPage";
import AccidentDetectionPage from "./pages/AccidentDetectionPage";
import EmergencyManagementPage from "./pages/EmergencyManagementPage";
import DriverManagementPage from "./pages/DriverManagementPage";
import VehicleManagementPage from "./pages/VehicleManagementPage";
import IncidentDetailPage from "./pages/IncidentDetailPage";
import MapResourcesPage from "./pages/MapResourcesPage";
import NotificationsPage from "./pages/NotificationsPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import AdminDashboard from "./pages/AdminDashboard";

function RoleHome() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to="/dashboard" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<RoleHome />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route
          path="/driver"
          element={
            <ProtectedRoute roles={["driver", "admin"]}>
              <DriverDashboard />
            </ProtectedRoute>
          }
        />
        <Route path="/service-desk" element={<ServiceDesk />} />
        <Route path="/monitoring" element={<CameraConsent><DriverMonitoringPage /></CameraConsent>} />
        <Route path="/sensors" element={<IoTSensorsPage />} />
        <Route path="/accidents" element={<AccidentDetectionPage />} />
        <Route
          path="/emergencies"
          element={
            <ProtectedRoute roles={["responder", "admin"]}>
              <EmergencyManagementPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/responder"
          element={
            <ProtectedRoute roles={["responder", "admin"]}>
              <EmergencyManagementPage />
            </ProtectedRoute>
          }
        />
        <Route path="/incidents/:id" element={<IncidentDetailPage />} />
        <Route path="/map" element={<MapResourcesPage />} />
        <Route
          path="/drivers"
          element={
            <ProtectedRoute roles={["responder", "admin"]}>
              <DriverManagementPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/vehicles"
          element={
            <ProtectedRoute roles={["driver", "responder", "admin"]}>
              <VehicleManagementPage />
            </ProtectedRoute>
          }
        />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route
          path="/analytics"
          element={
            <ProtectedRoute roles={["responder", "admin"]}>
              <AnalyticsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin"
          element={
            <ProtectedRoute roles={["admin"]}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />
      </Route>

      <Route path="*" element={<RoleHome />} />
    </Routes>
  );
}
