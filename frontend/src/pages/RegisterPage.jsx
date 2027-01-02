import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, AlertCircle } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { getErrorMessage } from "../services/api";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    phone: "",
    license_number: "",
    blood_group: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register({
        ...form,
        email: form.email.trim(),
        phone: form.phone || null,
        license_number: form.license_number || null,
        blood_group: form.blood_group || null,
      });
      navigate("/dashboard");
    } catch (err) {
      setError(getErrorMessage(err, "Registration failed"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen dg-grid-bg flex items-center justify-center p-4">
      <div className="w-full max-w-lg dg-card-glow p-6 sm:p-8 space-y-5">
        <div className="text-center space-y-1.5">
          <div className="w-11 h-11 mx-auto rounded-xl bg-[#00D9F5]/15 border border-[#00D9F5]/50 flex items-center justify-center">
            <Activity className="w-5 h-5 text-[#00D9F5]" />
          </div>
          <h1 className="text-xl font-bold text-[#E8F0FA]">Create Driver Account</h1>
          <p className="text-xs text-[#91A1B7]">
            Responder and admin accounts are created by an administrator
          </p>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-[#FF4057]/12 border border-[#FF4057]/50 text-[#FFC7CE] text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 text-[#FF4057]" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5 text-xs">
          <div>
            <label className="block text-[#91A1B7] mb-1">Full Name</label>
            <input required minLength={2} className="input-field" value={form.full_name} onChange={set("full_name")} />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[#91A1B7] mb-1">Email</label>
              <input type="email" required className="input-field" value={form.email} onChange={set("email")} />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Phone</label>
              <input className="input-field" value={form.phone} onChange={set("phone")} placeholder="+91-..." />
            </div>
          </div>

          <div>
            <label className="block text-[#91A1B7] mb-1">Password (min 8 characters)</label>
            <input type="password" required minLength={8} className="input-field" value={form.password} onChange={set("password")} />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[#91A1B7] mb-1">Driver License No.</label>
              <input className="input-field font-mono" value={form.license_number} onChange={set("license_number")} placeholder="TS09-..." />
            </div>
            <div>
              <label className="block text-[#91A1B7] mb-1">Blood Group</label>
              <input className="input-field" value={form.blood_group} onChange={set("blood_group")} placeholder="O+" />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
            {submitting ? "Creating account..." : "Create Account"}
          </button>
        </form>

        <p className="text-center text-xs text-[#91A1B7]">
          Already registered?{" "}
          <Link to="/login" className="text-[#00D9F5] hover:underline font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
