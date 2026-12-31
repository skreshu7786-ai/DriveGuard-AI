import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertCircle, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { getErrorMessage } from "../services/api";

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      navigate("/dashboard");
    } catch (err) {
      setError(getErrorMessage(err, "Invalid email or password"));
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail, demoPw) => {
    setEmail(demoEmail);
    setPassword(demoPw);
    setError("");
  };

  return (
    <div className="min-h-screen dg-grid-bg flex items-center justify-center p-4">
      <div className="w-full max-w-md dg-card-glow p-6 sm:p-8 space-y-6">
        <div className="text-center space-y-2">
          <div className="w-12 h-12 mx-auto rounded-xl bg-[#00D9F5]/15 border border-[#00D9F5]/50 flex items-center justify-center shadow-cyan">
            <Activity className="w-6 h-6 text-[#00D9F5]" />
          </div>
          <h1 className="text-xl font-bold tracking-wide text-[#E8F0FA]">
            DriveGuard <span className="text-[#00D9F5]">AI</span>
          </h1>
          <p className="text-xs text-[#91A1B7]">
            AI-Powered Vehicle Safety, Driver Monitoring & Emergency Telemetry
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-[#FF4057]/12 border border-[#FF4057]/50 text-[#FFC7CE] text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 text-[#FF4057]" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-[11px] uppercase tracking-wider font-semibold text-[#91A1B7] mb-1.5">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-[#62748E] absolute left-3 top-2.5" />
              <input
                type="email"
                required
                className="input-field pl-9"
                placeholder="operator@driveguard-demo.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider font-semibold text-[#91A1B7] mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-[#62748E] absolute left-3 top-2.5" />
              <input
                type="password"
                required
                className="input-field pl-9"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
            <ShieldCheck className="w-4 h-4" />
            {submitting ? "Authenticating..." : "Sign In to Console"}
          </button>
        </form>

        <div className="border-t border-[#1D2B3D] pt-4 space-y-2.5">
          <p className="text-[10px] font-mono uppercase tracking-widest text-[#91A1B7] text-center">
            Demo Operator Accounts
          </p>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => fillDemo("driver@driveguard-demo.com", "Driver@123!")}
              className="btn-secondary text-xs py-1.5 px-2"
            >
              Driver
            </button>
            <button
              type="button"
              onClick={() => fillDemo("responder@driveguard-demo.com", "Responder@123!")}
              className="btn-secondary text-xs py-1.5 px-2"
            >
              Responder
            </button>
            <button
              type="button"
              onClick={() => fillDemo("admin@driveguard-demo.com", "Admin@12345!")}
              className="btn-secondary text-xs py-1.5 px-2"
            >
              Admin
            </button>
          </div>
        </div>

        <p className="text-center text-xs text-[#91A1B7]">
          New operator or driver?{" "}
          <Link to="/register" className="text-[#00D9F5] hover:underline font-medium">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
