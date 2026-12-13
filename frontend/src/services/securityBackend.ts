import axios from "axios";

// A separate in-memory session: never attach security credentials to the
// unauthenticated EEG service. Reloading the page ends the local session.
export const client = axios.create({ baseURL: "/security-api", timeout: 30000 });
let accessToken: string | undefined;
export type SecurityUser = { id: string; email: string; role: "admin" | "doctor" | "researcher" };
export type PatientRow = { patient_id: string; brain_id?: string; created_at?: string };
client.interceptors.request.use(config => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});
client.interceptors.response.use(response => response, error => {
  if (error.response?.status === 401) { accessToken = undefined; window.dispatchEvent(new Event("security-session-ended")); }
  return Promise.reject(error);
});
export const securityBackend = {
  clearSession() { accessToken = undefined; },
  async login(email: string, password: string) {
    accessToken = undefined;
    const result = (await client.post<{access_token: string; user: SecurityUser}>("/auth/login", { email, password })).data;
    if (typeof result.access_token !== "string" || !result.user?.id || !result.user?.role) throw new Error("Invalid backend response");
    accessToken = result.access_token;
    return result.user;
  },
  async logout() { const token = accessToken; accessToken = undefined; if (token) await client.post("/auth/logout", null, { headers: { Authorization: `Bearer ${token}` } }); },
  patients: async () => (await client.get<PatientRow[]>("/patients")).data,
  patient: async (id: string) => (await client.get(`/patients/${encodeURIComponent(id)}`)).data,
  createPatient: async (full_name: string) => (await client.post<PatientRow>("/patients", { full_name })).data,
  vault: async (id: string) => (await client.get<{ brain_id: string; reports: { report_id: string; created_at: string; review_status: string }[] }>(`/vault/${encodeURIComponent(id)}`)).data,
  qr: async (id: string) => (await client.get<Blob>(`/vault/${encodeURIComponent(id)}/qr.png`, { responseType: "blob" })).data,
  report: async (id: string) => (await client.get<Blob>(`/reports/${encodeURIComponent(id)}`, { responseType: "blob" })).data,
  status: async () => (await client.get("/federated/status")).data,
  rounds: async () => (await client.get("/federated/rounds")).data,
  audit: async () => (await client.get("/security/audit-logs")).data,
};
export function securityError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 401) return "Session expired or credentials invalid. Sign in again.";
    if (error.response?.status === 403) return "Your account is not authorized for this action.";
    if (error.response?.status === 404) return "The record was not found or is not accessible.";
    if (error.response) return `The backend returned an error (${error.response.status}).`;
    return "Cannot reach the security backend. Check the proxy and service.";
  }
  return "Unable to complete the request.";
}
