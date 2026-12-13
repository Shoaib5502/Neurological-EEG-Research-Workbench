import { beforeEach, describe, expect, it } from "vitest";
import { type AxiosAdapter } from "axios";
import { eegEngine, engineError, engine } from "../src/services/eegEngine";

let requests: { url?: string; method?: string; data: unknown }[];
const adapter: AxiosAdapter = async (config) => {
  requests.push({ url: config.url, method: config.method, data: config.data });
  return { data: config.url === "/models" ? { models: [{ model_id: "test" }] } : { recording_id: "rec-1" }, status: 200, statusText: "OK", headers: {}, config };
};
describe("EEG engine contract", () => {
  beforeEach(() => { requests = []; engine.defaults.adapter = adapter; });
  it("lists registered models", async () => { expect(await eegEngine.models()).toEqual([{ model_id: "test" }]); expect(requests[0].url).toBe("/models"); });
  it("uses the backend snake_case contract and disables prediction persistence", async () => {
    await eegEngine.preprocess("rec-1"); await eegEngine.predict("rec-1", "model-1");
    expect(JSON.parse(requests[0].data as string)).toEqual({ recording_id: "rec-1" });
    expect(JSON.parse(requests[1].data as string)).toEqual({ recording_id: "rec-1", model_id: "model-1", save: false });
  });
  it("reports unexpected errors without leaking details", () => expect(engineError(new Error("secret"))).toBe("Unable to complete the request."));
});
