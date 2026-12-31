import axios from "axios";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("dg_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !window.location.pathname.startsWith("/login")) {
      localStorage.removeItem("dg_token");
      localStorage.removeItem("dg_user");
    }
    return Promise.reject(error);
  }
);

export function getErrorMessage(err, fallback = "Operation failed") {
  return (
    err?.response?.data?.detail ||
    err?.message ||
    fallback
  );
}

export default api;
