import { useEffect, useState } from "react";
import api from "../services/api";

export default function ServiceDesk() {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const load = () =>
    api.get("/api/safety/services").then((r) => { setItems(r.data); setError(""); }).catch(() => setError("Could not load service requests."));
  useEffect(() => {
    load();
    const id = setInterval(load, 3000);
    return () => clearInterval(id);
  }, []);
  const answer = (id, kind, accept) =>
    api.post(`/api/safety/services/${id}/${kind}`, { accept }).then(load).catch(load);

  return (
    <div className="space-y-4 text-sm">
      <p className="text-amber-400">Demo only: nothing is sent to a real hospital, ambulance or police station.</p>
      {error && <p className="text-red-400">{error}</p>}
      {!error && !items.length && <p>No open incidents from the last hour.</p>}
      {items.map((a) => (
        <div key={a.id} className="rounded-xl border border-slate-600 p-4 space-y-2">
          <p className="font-bold">{a.code} · {a.severity.toUpperCase()} · {a.plate}</p>
          <a className="underline" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${a.lat}&mlon=${a.lon}#map=16/${a.lat}/${a.lon}`}>Accident location: {a.lat.toFixed(5)}, {a.lon.toFixed(5)}</a>
          {a.notes && <p>{a.notes}</p>}
          {a.services.map((s) => (
            <div key={s.kind} className="flex flex-wrap items-center gap-2">
              <span className="capitalize">{s.kind}: {s.name} ({s.state.replace("_", " ")})</span>
              {s.state === "sent" && (
                <>
                  <button className="rounded bg-emerald-500 text-black px-3 py-1" onClick={() => answer(a.id, s.kind, true)}>Accept</button>
                  <button className="rounded bg-red-600 text-white px-3 py-1" onClick={() => answer(a.id, s.kind, false)}>Reject</button>
                </>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
