import { createBrowserRouter } from "react-router";
import ProtectedRoute from "./components/ProtectedRoute";
import AppLayout from "./layouts/AppLayout";
import BackendWorkspace from "./pages/BackendWorkspace";
import Dashboard from "./pages/Dashboard";
import EEGAnalysis from "./pages/EEGAnalysis";
import EEGUpload from "./pages/EEGUpload";
import FederatedLearning from "./pages/FederatedLearning";
import Login from "./pages/Login";
import NeuroVault from "./pages/NeuroVault";
import NotFound from "./pages/NotFound";
import PatientDetails from "./pages/PatientDetails";
import Patients from "./pages/Patients";
import Predictions from "./pages/Predictions";
import Reports from "./pages/Reports";
import Security from "./pages/Security";
import Settings from "./pages/Settings";

export const router = createBrowserRouter([
  { path: "/login", Component: Login },
  { path: "/live", Component: LiveWorkspace },
  {
    Component: ProtectedRoute,
    children: [
      {
        Component: AppLayout,
        children: [
          { index: true, Component: Dashboard },
          { path: "patients", Component: Patients },
          { path: "patients/:id", Component: PatientDetails },
          { path: "eeg/upload", Component: EEGUpload },
          { path: "eeg/analysis", Component: EEGAnalysis },
          { path: "predictions", Component: Predictions },
          { path: "predictions/:id", Component: Predictions },
          { path: "reports", Component: Reports },
          { path: "reports/:id", Component: Reports },
          { path: "vault", Component: NeuroVault },
          { path: "federated", Component: FederatedLearning },
          { path: "settings", Component: Settings },
          { path: "backend", Component: BackendWorkspace },
        ],
      },
    ],
  },
  {
    Component: () => <ProtectedRoute roles={["admin"]} />,
    children: [{ Component: AppLayout, children: [{ path: "security", Component: Security }] }],
  },
  { path: "*", Component: NotFound },
]);

function LiveWorkspace() {
  return <div className="min-h-screen bg-paper"><header className="border-b border-black/10 bg-white px-6 py-5"><a href="/" className="font-semibold">NeuroWorkbench</a><span className="ml-4 text-xs text-black/50">Research API workspace</span></header><main className="mx-auto max-w-6xl p-6"><p className="mb-6 rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900">Research prototype only. Do not use for diagnosis or patient care. Use test data until security and end-to-end review are complete.</p><BackendWorkspace /></main></div>;
}
