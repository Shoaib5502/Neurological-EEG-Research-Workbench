import axios from "axios";

// Live integration is disabled until API and security contracts are verified.
export const DEMO_MODE = true;

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 20_000,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("nrw_access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      sessionStorage.removeItem("nrw_access_token");
      sessionStorage.removeItem("nrw_user");
    }
    return Promise.reject(error);
  },
);

export const demoDelay = <T>(value: T, ms = 280) =>
  new Promise<T>((resolve) => window.setTimeout(() => resolve(value), ms));

export function apiErrorMessage(error: unknown) {
  if (axios.isAxiosError(error)) {
    return (error.response?.data as { message?: string })?.message || error.message;
  }
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}
