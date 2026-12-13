import {
  Activity,
  BrainCircuit,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LockKeyhole,
  Settings,
  ShieldCheck,
  UploadCloud,
  Users,
  X,
} from "lucide-react";
import { NavLink } from "react-router";
import { useAuth } from "../contexts/AuthContext";

const items = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/patients", label: "Participants", icon: Users },
  { to: "/eeg/upload", label: "Upload EEG", icon: UploadCloud },
  { to: "/eeg/analysis", label: "Signal analysis", icon: Activity },
  { to: "/predictions", label: "Predictions", icon: BrainCircuit },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/vault", label: "Neuro Vault", icon: LockKeyhole },
  { to: "/federated", label: "Federated lab", icon: FlaskConical },
  { to: "/security", label: "Security", icon: ShieldCheck, roles: ["admin"] },
  { to: "/settings", label: "Settings", icon: Settings },
  { to: "/backend", label: "Backend workspace", icon: LockKeyhole },
];

export default function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { user } = useAuth();
  return (
    <>
      {open && (
        <button
          aria-label="Close navigation"
          className="fixed inset-0 z-30 bg-black/25 lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[278px] flex-col border-r border-black/7 bg-[#eef2ee] p-4 transition-transform lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}
      >
        <div className="flex h-16 items-center justify-between px-3">
          <NavLink to="/" className="flex items-center gap-3" onClick={onClose}>
            <span className="grid size-9 place-items-center rounded-full bg-ink text-lime">
              <Activity size={17} />
            </span>
            <span>
              <b className="block text-[15px] tracking-tight">NeuroWorkbench</b>
              <span className="block font-mono text-[8px] uppercase tracking-[0.15em] text-black/40">
                Research environment
              </span>
            </span>
          </NavLink>
          <button className="lg:hidden" onClick={onClose}>
            <X size={20} />
          </button>
        </div>
        <nav className="mt-7 space-y-1">
          <p className="eyebrow mb-3 px-3">Workspace</p>
          {items
            .filter((item) => !item.roles || item.roles.includes(user?.role || ""))
            .map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                onClick={onClose}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium ${isActive ? "bg-ink text-white shadow-sm" : "text-black/55 hover:bg-white/70 hover:text-ink"}`
                }
              >
                <Icon size={17} strokeWidth={1.8} />
                <span>{label}</span>
              </NavLink>
            ))}
        </nav>
        <div className="mt-auto rounded-[1.4rem] bg-white/75 p-4">
          <div className="flex items-center justify-between">
            <span className="eyebrow">API connection</span>
            <span className="size-2 rounded-full bg-teal" />
          </div>
          <p className="mt-2 text-xs font-semibold">Research demo adapter</p>
          <p className="mt-1 text-[10px] leading-relaxed text-black/40">
            Simulated data only. Backend integration is not verified.
          </p>
        </div>
      </aside>
    </>
  );
}
