import { createContext, useCallback, useContext, useEffect, useState } from "react";
import api from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem("dg_token"));
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem("dg_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(Boolean(localStorage.getItem("dg_token")));

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    let active = true;
    api
      .get("/api/auth/me")
      .then((res) => {
        if (!active) return;
        setUser(res.data);
        localStorage.setItem("dg_user", JSON.stringify(res.data));
      })
      .catch(() => {
        if (!active) return;
        localStorage.removeItem("dg_token");
        localStorage.removeItem("dg_user");
        setToken(null);
        setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [token]);

  const login = useCallback(async (email, password) => {
    const res = await api.post("/api/auth/login", { email, password });
    const { access_token, user: u } = res.data;
    localStorage.setItem("dg_token", access_token);
    localStorage.setItem("dg_user", JSON.stringify(u));
    setToken(access_token);
    setUser(u);
    return u;
  }, []);

  const register = useCallback(async (payload) => {
    const res = await api.post("/api/auth/register", payload);
    const { access_token, user: u } = res.data;
    localStorage.setItem("dg_token", access_token);
    localStorage.setItem("dg_user", JSON.stringify(u));
    setToken(access_token);
    setUser(u);
    return u;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (token) await api.post("/api/auth/logout");
    } catch {
      // Ignore network errors during stateless logout
    } finally {
      localStorage.removeItem("dg_token");
      localStorage.removeItem("dg_user");
      setToken(null);
      setUser(null);
    }
  }, [token]);

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
