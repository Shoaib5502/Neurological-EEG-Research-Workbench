import axios from "axios";

// This API is unauthenticated. It is available only for opt-in, synthetic-data
// development and must not receive credentials, identifiers, or real EEG.
export const engine = axios.create({ baseURL: "/api", timeout: 120_000 });
export interface EngineModel { model_id: string; version: string; task: string; status: string }
export interface EngineUpload {
  recording_id: string; status: string; message: string;
  metadata: { file_name?: string; sfreq?: number; n_channels?: number; duration_seconds?: number };
  validation: { warnings: string[] };
}
export interface EnginePreprocess { recording_id: string; status: string; n_windows: number; warnings: string[]; bad_channels: string[] }
export interface EnginePrediction {
  prediction_id: string; recording_id: string; predicted_class: string; class_scores: Record<string, number>;
  model_id: string; model_version: string; timestamp: string; review_status: string; limitations: string[]; research_only: boolean;
}
export const eegEngine = {
  models: async () => (await engine.get<{ models: EngineModel[] }>("/models", { params: { status: "active" } })).data.models,
  upload: async (file: File, onProgress: (n: number) => void) => {
    const form = new FormData(); form.append("file", file);
    return (await engine.post<EngineUpload>("/eeg/upload", form, {
      onUploadProgress: (event) => { if (event.total) onProgress(Math.round(event.loaded / event.total * 100)); },
    })).data;
  },
  preprocess: async (recording_id: string) => (await engine.post<EnginePreprocess>("/eeg/preprocess", { recording_id })).data,
  predict: async (recording_id: string, model_id: string) => (await engine.post<EnginePrediction>("/predict", { recording_id, model_id, save: false })).data,
};
export function engineError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (detail && typeof detail.message === "string") return detail.message;
    if (error.code === "ECONNABORTED") return "The backend timed out.";
    return error.response ? `Backend request failed (${error.response.status}).` : "Cannot reach the EEG backend. Check the development proxy.";
  }
  return "Unable to complete the request.";
}
