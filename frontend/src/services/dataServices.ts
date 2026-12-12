import {
  demoAudit,
  demoClients,
  demoPatients,
  demoPredictions,
  demoRecordings,
  demoReports,
  demoSummary,
} from "../data/demo";
import type {
  AuditEvent,
  DashboardSummary,
  FederatedClient,
  Patient,
  Prediction,
  Recording,
  Report,
} from "../types";
import { api, DEMO_MODE, demoDelay } from "./api";

export const dashboardService = {
  summary: async () =>
    DEMO_MODE
      ? demoDelay(demoSummary)
      : (await api.get<DashboardSummary>("/dashboard/summary")).data,
};
export const patientService = {
  list: async () =>
    DEMO_MODE ? demoDelay(demoPatients) : (await api.get<Patient[]>("/patients")).data,
  get: async (id: string) =>
    DEMO_MODE
      ? demoDelay(demoPatients.find((p) => p.id === id))
      : (await api.get<Patient>(`/patients/${id}`)).data,
  create: async (data: Partial<Patient>) =>
    DEMO_MODE
      ? demoDelay({
          ...demoPatients[0],
          ...data,
          id: `p-${Date.now()}`,
          displayId: `NRW-${Math.floor(Math.random() * 9000)}`,
        })
      : (await api.post<Patient>("/patients", data)).data,
};
export const eegService = {
  recordings: async (patientId?: string) => {
    const rows = patientId
      ? demoRecordings.filter((r) => r.patientId === patientId)
      : demoRecordings;
    return DEMO_MODE
      ? demoDelay(rows)
      : (await api.get<Recording[]>("/eeg/recordings", { params: { patientId } })).data;
  },
  upload: async (form: FormData, onProgress: (value: number) => void) => {
    if (DEMO_MODE) {
      for (const value of [18, 43, 71, 100]) {
        await demoDelay(null, 180);
        onProgress(value);
      }
      return {
        ...demoRecordings[0],
        id: `rec-${Date.now()}`,
        filename: (form.get("file") as File)?.name || "recording.edf",
      };
    }
    return (
      await api.post<Recording>("/eeg/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (event) =>
          onProgress(Math.round((event.loaded / (event.total || event.loaded)) * 100)),
      })
    ).data;
  },
  preprocess: async (recordingId: string) =>
    DEMO_MODE
      ? demoDelay({ recordingId, status: "ready", warnings: [] })
      : (await api.post("/eeg/preprocess", { recordingId })).data,
};
export const predictionService = {
  list: async () =>
    DEMO_MODE ? demoDelay(demoPredictions) : (await api.get<Prediction[]>("/predictions")).data,
  get: async (id: string) =>
    DEMO_MODE
      ? demoDelay(demoPredictions.find((p) => p.id === id) || demoPredictions[0])
      : (await api.get<Prediction>(`/predictions/${id}`)).data,
  run: async (recordingId: string) =>
    DEMO_MODE
      ? demoDelay(demoPredictions[0], 900)
      : (await api.post<Prediction>("/predict", { recordingId })).data,
};
export const reportService = {
  list: async () =>
    DEMO_MODE ? demoDelay(demoReports) : (await api.get<Report[]>("/reports")).data,
  get: async (id: string) =>
    DEMO_MODE
      ? demoDelay(demoReports.find((r) => r.id === id) || demoReports[0])
      : (await api.get<Report>(`/reports/${id}`)).data,
};
export const vaultService = {
  get: async (brainId: string) =>
    DEMO_MODE
      ? demoDelay(demoReports.find((r) => r.brainId === brainId))
      : (await api.get<Report>(`/vault/${encodeURIComponent(brainId)}`)).data,
  createBrainId: async (patientId: string) =>
    DEMO_MODE
      ? demoDelay({ brainId: `NV-DEMO-${patientId.toUpperCase()}` })
      : (await api.post<{ brainId: string }>("/vault/brain-id", { patientId })).data,
};
export const federatedService = {
  status: async () =>
    DEMO_MODE
      ? demoDelay({
          round: 48,
          modelVersion: "2.4.1",
          aggregation: "Collecting updates",
          clients: demoClients,
        })
      : (
          await api.get<{
            round: number;
            modelVersion: string;
            aggregation: string;
            clients: FederatedClient[];
          }>("/federated/status")
        ).data,
  rounds: async () =>
    DEMO_MODE
      ? demoDelay([
          { round: 47, accuracy: 0.914, loss: 0.184 },
          { round: 46, accuracy: 0.906, loss: 0.201 },
          { round: 45, accuracy: 0.899, loss: 0.218 },
        ])
      : (await api.get("/federated/rounds")).data,
  startRound: async () =>
    DEMO_MODE ? demoDelay({ accepted: true }) : (await api.post("/federated/rounds")).data,
};
export const securityService = {
  auditLogs: async () =>
    DEMO_MODE
      ? demoDelay<AuditEvent[]>(demoAudit)
      : (await api.get<AuditEvent[]>("/security/audit-logs")).data,
};
