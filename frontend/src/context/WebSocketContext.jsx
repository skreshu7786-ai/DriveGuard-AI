import { createContext, useContext, useEffect, useRef, useState } from "react";
import { useAuth } from "./AuthContext";
import { useToast } from "./ToastContext";

const WebSocketContext = createContext(null);

function resolveWsUrl(token) {
  const configured = import.meta.env.VITE_WS_BASE_URL;
  if (configured) {
    return `${configured.replace(/\/$/, "")}/ws/live?token=${encodeURIComponent(token)}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/live?token=${encodeURIComponent(token)}`;
}

export function WebSocketProvider({ children }) {
  const { token, user } = useAuth();
  const { notify } = useToast();
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState(null);
  const [liveReadings, setLiveReadings] = useState([]);
  const wsRef = useRef(null);
  const listenersRef = useRef(new Set());

  useEffect(() => {
    if (!token || !user) {
      setConnected(false);
      return undefined;
    }

    let closed = false;
    let reconnectTimer = null;

    const connect = () => {
      try {
        const ws = new WebSocket(resolveWsUrl(token));
        wsRef.current = ws;

        ws.onopen = () => {
          if (!closed) setConnected(true);
        };
        ws.onclose = () => {
          if (!closed) {
            setConnected(false);
            reconnectTimer = setTimeout(connect, 4000);
          }
        };
        ws.onerror = () => {
          ws.close();
        };
        ws.onmessage = (evt) => {
          try {
            const msg = JSON.parse(evt.data);
            setLastEvent({ ...msg, receivedAt: Date.now() });
            listenersRef.current.forEach((fn) => fn(msg));

            if (msg.event === "sensor_reading") {
              setLiveReadings((prev) => [msg.data, ...prev].slice(0, 40));
            } else if (msg.event === "accident_alert") {
              notify(
                `${msg.data.is_simulated ? "[SIM] " : ""}Emergency Alert ${msg.data.incident_code}: Severity ${String(
                  msg.data.preliminary_severity || ""
                ).toUpperCase()}`,
                "error",
                8000
              );
            } else if (msg.event === "driver_warning") {
              notify(msg.data.warning_message, "warning", 5500);
            } else if (msg.event === "accident_cancelled") {
              notify(`Incident ${msg.data.incident_code} cancelled as false alarm`, "info", 5000);
            }
          } catch {
            // Ignore malformed frames
          }
        };
      } catch {
        setConnected(false);
      }
    };

    connect();
    const pingId = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send("ping");
      }
    }, 25000);

    return () => {
      closed = true;
      clearInterval(pingId);
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (wsRef.current) wsRef.current.close();
    };
  }, [token, user, notify]);

  const subscribe = (fn) => {
    listenersRef.current.add(fn);
    return () => listenersRef.current.delete(fn);
  };

  return (
    <WebSocketContext.Provider value={{ connected, lastEvent, liveReadings, subscribe }}>
      {children}
    </WebSocketContext.Provider>
  );
}

export function useWebSocket() {
  return useContext(WebSocketContext) || { connected: false, lastEvent: null, liveReadings: [], subscribe: () => () => {} };
}
