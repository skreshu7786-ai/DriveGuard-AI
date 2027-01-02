import { useState } from "react";
import { useAuth } from "../context/AuthContext";

export default function CameraConsent({ children }) {
  const { user } = useAuth();
  const key = `dg_camera_consent_${user?.id}`;
  const [ok, setOk] = useState(() => localStorage.getItem(key) === "yes");
  if (ok) {
    return (
      <>
        <button className="text-xs underline mb-2" onClick={() => { localStorage.removeItem(key); setOk(false); }}>Withdraw camera consent</button>
        {children}
      </>
    );
  }
  return (
    <div className="max-w-md mx-auto rounded-xl border p-5 text-sm space-y-3">
      <h2 className="font-bold text-base">Camera consent</h2>
      <p>Camera frames are sent to the DriveGuard server to detect drowsiness. Monitoring results are saved. Without consent, drowsiness protection stays off.</p>
      <button className="rounded-lg bg-cyan-400 text-black font-bold px-4 py-2" onClick={() => { localStorage.setItem(key, "yes"); setOk(true); }}>I agree</button>
    </div>
  );
}
