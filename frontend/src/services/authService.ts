import type { User } from "../types";
import { api, DEMO_MODE, demoDelay } from "./api";

interface LoginResponse {
  accessToken: string;
  user: User;
}

export const authService = {
  async login(email: string, password: string) {
    const result = DEMO_MODE
      ? await demoDelay<LoginResponse>({
          accessToken: "demo-session-token",
          user: {
            id: "u-01",
            name: "Dr. Maya Rahman",
            email,
            role: email.includes("admin") ? "admin" : "researcher",
          },
        })
      : (await api.post<LoginResponse>("/auth/login", { email, password })).data;
    sessionStorage.setItem("nrw_access_token", result.accessToken);
    sessionStorage.setItem("nrw_user", JSON.stringify(result.user));
    return result.user;
  },
  logout() {
    sessionStorage.removeItem("nrw_access_token");
    sessionStorage.removeItem("nrw_user");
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
