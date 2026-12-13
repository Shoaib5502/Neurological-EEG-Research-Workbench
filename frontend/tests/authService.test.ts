import { beforeEach, describe, expect, it } from "vitest";
import type { AxiosAdapter } from "axios";
import { AxiosError } from "axios";
import { authService, authClient } from "../src/services/authService";

// vitest defaults to a Node environment with no sessionStorage; stub it.
function stubSessionStorage() {
  const store: Record<string, string> = {};
  (globalThis as unknown as { sessionStorage: Storage }).sessionStorage = {
    getItem: (k: string) => (k in store ? store[k] : null),
    setItem: (k: string, v: string) => {
      store[k] = String(v);
    },
    removeItem: (k: string) => {
      delete store[k];
    },
    clear: () => {
      Object.keys(store).forEach((k) => delete store[k]);
    },
    key: (i: number) => Object.keys(store)[i] ?? null,
    length: Object.keys(store).length,
  } as Storage;
}

let requests: { url?: string; data: unknown; authorization?: string }[];
let responder: () => unknown;

const adapter: AxiosAdapter = async (config) => {
  requests.push({ url: config.url, data: config.data, authorization: config.headers?.Authorization as string | undefined });
  return responder() as never;
};

describe("authService (live security backend)", () => {
  beforeEach(() => {
    stubSessionStorage();
    requests = [];
    authClient.defaults.adapter = adapter;
    responder = () => {
      throw new Error("responder not set");
    };
  });

  it("authenticates against the security backend and persists the session", async () => {
    responder = () => ({
      data: { access_token: "real-jwt", user: { id: "u1", email: "doc@x.test", role: "doctor" } },
      status: 200, statusText: "OK", headers: {}, config: {},
    });
    const user = await authService.login("doc@x.test", "a-valid-password-123");
    expect(requests[0].url).toBe("/auth/login");
    expect(JSON.parse(requests[0].data as string)).toEqual({ email: "doc@x.test", password: "a-valid-password-123" });
    expect(requests[0].authorization).toBeUndefined();
    expect(user.role).toBe("doctor");
    expect(sessionStorage.getItem("nrw_access_token")).toBe("real-jwt");
  });

  it("rejects wrong credentials with a clear message and stores nothing", async () => {
    responder = () => {
      throw new AxiosError("bad", "ERR_BAD_REQUEST", undefined, undefined, { status: 401, data: { detail: "Invalid email or password" } } as never);
    };
    await expect(authService.login("doc@x.test", "wrong")).rejects.toThrow("Invalid email or password.");
    expect(sessionStorage.getItem("nrw_access_token")).toBeNull();
  });

  it("reports an unreachable backend", async () => {
    responder = () => {
      throw new AxiosError("network", "ERR_NETWORK");
    };
    await expect(authService.login("doc@x.test", "a-valid-password-123")).rejects.toThrow(/cannot reach the security backend/i);
  });

  it("logs out: clears the local session and revokes server-side", async () => {
    responder = () => ({
      data: { access_token: "real-jwt", user: { id: "u1", email: "admin@x.test", role: "admin" } },
      status: 200, statusText: "OK", headers: {}, config: {},
    });
    await authService.login("admin@x.test", "administrator pw 123");
    requests = [];
    responder = () => ({ data: null, status: 204, statusText: "No Content", headers: {}, config: {} });
    authService.logout();
    // the server-side revoke is fired best-effort; let it flush
    await new Promise((r) => setTimeout(r, 10));
    expect(sessionStorage.getItem("nrw_access_token")).toBeNull();
    expect(requests.some((r) => r.url === "/auth/logout" && r.authorization === "Bearer real-jwt")).toBe(true);
  });
});
