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
