import { useEffect, useRef, useState } from "react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useWebSocket } from "../context/WebSocketContext";

const say = (text) => window.speechSynthesis?.speak(new SpeechSynthesisUtterance(text));

export default function SafetyAssist() {
  const { user } = useAuth();
  const { subscribe } = useWebSocket();
  const [alert, setAlert] = useState(null);
  const [msg, setMsg] = useState("");
  const spoken = useRef(0);
  const isDriver = user?.role === "driver";

  useEffect(() => {
    if (!isDriver) return undefined;
    return subscribe((m) => {
      if (m.event === "driver_warning" && Date.now() - spoken.current > 8000) {
        spoken.current = Date.now();
        say(m.data.warning_message);
      }
    });
  }, [isDriver, subscribe]);

  useEffect(() => {
    if (!isDriver) return undefined;
    const poll = () => api.get("/api/safety/active").then((r) => setAlert(r.data)).catch(() => {});
    const id = setInterval(poll, 2000);
    return () => clearInterval(id);
  }, [isDriver]);

  const counting = alert?.cancel_seconds > 0;
  useEffect(() => {
    if (counting) say("Emergency detected. Press I am OK to cancel.");
  }, [counting, alert?.id]);

  if (!isDriver) return null;

  const fail = (e) => setMsg(e.response?.data?.detail || "Request failed. Call emergency services directly.");
  const send = (location) =>
    api.post("/api/safety/sos", location).then((r) => { setAlert(r.data); setMsg(`SOS sent: ${r.data.code}`); }).catch(fail);
  const sos = () => {
    setMsg("Sending SOS...");
    if (!navigator.geolocation) return send({});
    return navigator.geolocation.getCurrentPosition(
      (p) => send({ latitude: p.coords.latitude, longitude: p.coords.longitude }),
      () => send({}),
      { timeout: 5000 }
    );
  };
  const imOk = () =>
    api.post(`/api/safety/${alert.id}/im-ok`).then(() => { setAlert(null); setMsg("Alert cancelled"); }).catch(fail);

  return (
    <div className="fixed bottom-4 left-4 z-[2000] flex flex-col items-start gap-2">
      {msg && <button onClick={() => setMsg("")} className="rounded-lg bg-slate-800 text-white text-xs px-3 py-2">{msg}</button>}
      {counting && (
        <button onClick={imOk} className="rounded-xl bg-amber-400 text-black font-bold px-5 py-4">
          I'm OK, cancel ({alert.cancel_seconds}s)
        </button>
      )}
      <button onClick={sos} className="rounded-full bg-red-600 text-white font-bold w-16 h-16 shadow-lg">SOS</button>
    </div>
  );
}
