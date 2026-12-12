import type {
  AuditEvent,
  DashboardSummary,
  FederatedClient,
  Patient,
  Prediction,
  Recording,
  Report,
} from "../types";

export const demoSummary: DashboardSummary = {
  participants: 1284,
  recordings: 3672,
  predictions: 3411,
  pendingReviews: 18,
  modelVersion: "NeuroNet 2.4.1",
  federationStatus: "Round 48 active",
};

export const demoPatients: Patient[] = [
  {
    id: "p-001",
    displayId: "NRW-1042",
    ageBand: "45–54",
    sex: "Female",
    cohort: "Epilepsy study",
    recordings: 8,
    lastActivity: "Today, 09:42",
    consent: "Active",
  },
  {
    id: "p-002",
    displayId: "NRW-1038",
    ageBand: "25–34",
    sex: "Male",
    cohort: "Sleep cohort",
    recordings: 4,
    lastActivity: "Yesterday",
    consent: "Active",
  },
  {
    id: "p-003",
    displayId: "NRW-1029",
    ageBand: "65–74",
    sex: "Female",
    cohort: "Cognitive study",
    recordings: 12,
    lastActivity: "18 Jun 2026",
    consent: "Active",
  },
  {
    id: "p-004",
    displayId: "NRW-1017",
    ageBand: "35–44",
    sex: "Non-binary",
    cohort: "Control group",
    recordings: 2,
    lastActivity: "15 Jun 2026",
    consent: "Pending",
  },
  {
    id: "p-005",
    displayId: "NRW-1004",
    ageBand: "55–64",
    sex: "Male",
    cohort: "Epilepsy study",
    recordings: 6,
    lastActivity: "12 Jun 2026",
    consent: "Active",
  },
];

export const demoRecordings: Recording[] = [
  {
    id: "rec-8821",
    patientId: "p-001",
    filename: "session_08.edf",
    format: "EDF",
    duration: "24:12",
    channels: 19,
    sampleRate: 256,
    uploadedAt: "Today, 09:42",
    status: "ready",
    quality: 94,
  },
  {
    id: "rec-8754",
    patientId: "p-001",
    filename: "session_07.fif",
    format: "FIF",
    duration: "18:40",
    channels: 32,
    sampleRate: 512,
    uploadedAt: "04 Jun 2026",
    status: "reviewed",
    quality: 89,
  },
  {
    id: "rec-8712",
    patientId: "p-002",
    filename: "sleep_night_04.bdf",
    format: "BDF",
    duration: "07:42:19",
    channels: 24,
    sampleRate: 256,
    uploadedAt: "02 Jun 2026",
    status: "processing",
    quality: 78,
  },
];

export const demoPredictions: Prediction[] = [
  {
    id: "pred-2948",
    recordingId: "rec-8821",
    predictedClass: "Focal activity pattern",
    scores: [
      { name: "Focal", score: 0.82 },
      { name: "Generalized", score: 0.11 },
      { name: "Normal", score: 0.07 },
    ],
    modelName: "NeuroNet",
    modelVersion: "2.4.1",
    createdAt: "Today, 09:48",
    reviewStatus: "Awaiting clinician review",
  },
  {
    id: "pred-2931",
    recordingId: "rec-8754",
    predictedClass: "No significant pattern",
    scores: [
      { name: "Normal", score: 0.91 },
      { name: "Focal", score: 0.06 },
      { name: "Generalized", score: 0.03 },
    ],
    modelName: "NeuroNet",
    modelVersion: "2.4.1",
    createdAt: "04 Jun 2026",
    reviewStatus: "Reviewed",
  },
];

export const demoReports: Report[] = [
  {
    id: "rpt-5901",
    patientId: "p-001",
    brainId: "NV-7F3A-91C2",
    title: "EEG research assessment",
    createdAt: "18 Jun 2026",
    status: "Clinician reviewed",
    author: "Dr. H. Malik",
  },
  {
    id: "rpt-5877",
    patientId: "p-003",
    brainId: "NV-2D8B-44F0",
    title: "Longitudinal signal review",
    createdAt: "16 Jun 2026",
    status: "Final",
    author: "Dr. A. Sen",
  },
  {
    id: "rpt-5820",
    patientId: "p-002",
    brainId: "NV-0A1E-62D4",
    title: "Sleep cohort screening",
    createdAt: "11 Jun 2026",
    status: "Draft",
    author: "R. Chen",
  },
];

export const demoClients: FederatedClient[] = [
  {
    id: "cl-01",
    name: "North Research Node",
    status: "training",
    type: "simulated",
    samples: 842,
    lastSeen: "Now",
  },
  {
    id: "cl-02",
    name: "Coastal Research Node",
    status: "online",
    type: "simulated",
    samples: 611,
    lastSeen: "12 sec ago",
  },
  {
    id: "cl-03",
    name: "Central Teaching Node",
    status: "online",
    type: "simulated",
    samples: 1034,
    lastSeen: "24 sec ago",
  },
  {
    id: "cl-04",
    name: "West Research Node",
    status: "offline",
    type: "simulated",
    samples: 408,
    lastSeen: "2 hr ago",
  },
];

export const demoAudit: AuditEvent[] = [
  {
    id: "a-1",
    actor: "Dr. H. Malik",
    action: "Viewed report",
    target: "rpt-5901",
    timestamp: "10:02:14",
    severity: "info",
  },
  {
    id: "a-2",
    actor: "R. Chen",
    action: "Uploaded recording",
    target: "rec-8821",
    timestamp: "09:42:08",
    severity: "info",
  },
  {
    id: "a-3",
    actor: "System",
    action: "Denied expired session",
    target: "API gateway",
    timestamp: "08:17:51",
    severity: "warning",
  },
  {
    id: "a-4",
    actor: "Federation",
    action: "Model aggregation complete",
    target: "round-47",
    timestamp: "07:30:00",
    severity: "info",
  },
];

export const waveform = Array.from({ length: 120 }, (_, index) => ({
  t: Number((index * 0.04).toFixed(2)),
  fp1: Math.sin(index * 0.42) * 18 + Math.sin(index * 1.8) * 5,
  fp2: Math.cos(index * 0.38) * 14 + Math.sin(index * 1.4) * 4,
  c3: Math.sin(index * 0.24 + 2) * 20 + Math.cos(index * 1.2) * 3,
}));
