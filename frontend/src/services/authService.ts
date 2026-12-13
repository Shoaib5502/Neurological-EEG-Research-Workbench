import axios from "axios";
import type { User } from "../types";

// Authentication is ALWAYS validated against the real Security & Neuro Vault
// API (proxied at /security-api -> backend.main on port 8001). The
// illustrative-data DEMO_MODE flag in api.ts does NOT apply to sign-in: the
// backend rejects unknown emails and wrong passwords with HTTP 401.
//
// This client is deliberately separate from the unauthenticated EEG-engine
// `api` client (baseURL /api) so security credentials are never attached to
// the EEG service.
export const authClient = axios.create({
  baseURL: "/security-api",
  timeout: 20_000,
  headers: { "Content-Type": "application/json" },
});

interface BackendLoginResponse {
  access_token: string;
  refresh_token?: string;
  user: { id: string; email: string; role: "admin" | "doctor" | "researcher" };
}

function toUser(u: BackendLoginResponse["user"]): User {
  const handle = u.email.split("@")[0].replace(/[._+-]+/g, " ").trim();
  const name = handle
    ? handle.replace(/\b\w/g, (c) => c.toUpperCase())
    : u.email;
  return { id: u.id, name, email: u.email, role: u.role };
}

function authErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    if (error.response?.status === 401) return "Invalid email or password.";
    if (error.response?.status === 422) return "Email or password is malformed.";
    if (!error.response) return "Cannot reach the security backend. Start it and try again.";
    return `Sign-in failed (${error.response.status}).`;
  }
  return "Sign-in failed. Please try again.";
}

export const authService = {
  async login(email: string, password: string): Promise<User> {
    let result: BackendLoginResponse;
    try {
      result = (await authClient.post<BackendLoginResponse>("/auth/login", { email, password })).data;
    } catch (error) {
      throw new Error(authErrorMessage(error));
    }
    if (typeof result.access_token !== "string" || !result.user?.id || !result.user?.role) {
      throw new Error("Invalid backend response.");
    }
    const user = toUser(result.user);
    sessionStorage.setItem("nrw_access_token", result.access_token);
    sessionStorage.setItem("nrw_user", JSON.stringify(user));
    return user;
  },
  logout(): void {
    // Clear the local session synchronously first so the UI reacts instantly,
    // then revoke the server-side session best-effort (don't block on network).
    const token = sessionStorage.getItem("nrw_access_token");
    sessionStorage.removeItem("nrw_access_token");
    sessionStorage.removeItem("nrw_user");
    if (token) {
      authClient
        .post("/auth/logout", null, { headers: { Authorization: `Bearer ${token}` } })
        .catch(() => {
          /* best-effort: session is already cleared locally */
        });
    }
  },
  currentUser(): User | null {
    const raw = sessionStorage.getItem("nrw_user");
    if (!raw) return null;
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  },
};
