import { beforeEach, describe, expect, it } from "vitest";
import type { AxiosAdapter } from "axios";
import { client, securityBackend } from "../src/services/securityBackend";

let requests: {url?: string; authorization?: string; data: unknown}[];
const adapter: AxiosAdapter = async config => {
  requests.push({ url: config.url, authorization: config.headers.Authorization as string | undefined, data: config.data });
  const data = config.url === "/auth/login" ? { access_token: "test-token", user: { id: "u", email: "test@example.org", role: "doctor" } } : [];
  return { data, status: 200, statusText: "OK", headers: {}, config };
};
describe("security API session", () => {
  beforeEach(() => { securityBackend.clearSession(); requests = []; client.defaults.adapter = adapter; });
  it("keeps bearer authorization separate and clears it after logout", async () => {
    await securityBackend.login("test@example.org", "password");
    await securityBackend.patients();
    await securityBackend.logout();
    await securityBackend.patients();
    expect(requests.map(r => r.url)).toEqual(["/auth/login", "/patients", "/auth/logout", "/patients"]);
    expect(requests[0].authorization).toBeUndefined();
    expect(requests[1].authorization).toBe("Bearer test-token");
    expect(requests[2].authorization).toBe("Bearer test-token");
    expect(requests[3].authorization).toBeUndefined();
  });
  it("encodes IDs and uses documented patient request fields", async () => {
    await securityBackend.createPatient("Test Person"); await securityBackend.patient("a/b");
    expect(JSON.parse(requests[0].data as string)).toEqual({ full_name: "Test Person" });
    expect(requests[1].url).toBe("/patients/a%2Fb");
  });
});
