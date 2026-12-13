export type Role = "researcher" | "doctor" | "admin";
export type Status = "ready" | "processing" | "pending" | "reviewed" | "alert";

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
}

export interface Patient {
  id: string;
  displayId: string;
  ageBand: string;
  sex: string;
  cohort: string;
  recordings: number;
  lastActivity: string;
  consent: "Active" | "Pending";
}

export interface Recording {
  id: string;
  patientId: string;
  filename: string;
  format: string;
  duration: string;
  channels: number;
  sampleRate: number;
  uploadedAt: string;
  status: Status;
  quality: number;
}

export interface Prediction {
  id: string;
  recordingId: string;
  predictedClass: string;
  scores: { name: string; score: number }[];
  modelName: string;
  modelVersion: string;
  createdAt: string;
  reviewStatus: string;
}

export interface Report {
  id: string;
  patientId: string;
  brainId: string;
  title: string;
  createdAt: string;
  status: string;
  author: string;
}

export interface DashboardSummary {
  participants: number;
  recordings: number;
  predictions: number;
  pendingReviews: number;
  modelVersion: string;
  federationStatus: string;
}

export interface FederatedClient {
  id: string;
  name: string;
  status: "online" | "offline" | "training";
  type: "simulated" | "verified";
  samples: number;
  lastSeen: string;
}

export interface AuditEvent {
  id: string;
  actor: string;
  action: string;
  target: string;
  timestamp: string;
  severity: "info" | "warning" | "critical";
}
