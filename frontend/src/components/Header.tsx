import { Bell, LogOut, Menu, Search } from "lucide-react";
import { useLocation, useNavigate } from "react-router";
import { useAuth } from "../contexts/AuthContext";
import { securityBackend } from "../services/securityBackend";
import { DEMO_MODE } from "../services/api";

const titles: Record<string, string> = {
  patients: "Participants",
  eeg: "EEG workspace",
  predictions: "Prediction results",
  reports: "Reports",
  vault: "Neuro Vault",
  federated: "Federated lab",
  security: "Security posture",
  settings: "Profile settings",
};

export default function Header({ onMenu }: { onMenu: () => void }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const section = pathname.split("/")[1];
  const title = section ? titles[section] || "Research workspace" : "Research overview";
  return (
    <header className="sticky top-0 z-20 flex min-h-20 items-center justify-between border-b border-black/6 bg-paper/85 px-5 backdrop-blur-xl sm:px-8">
      <div className="flex items-center gap-3">
        <button
          onClick={onMenu}
          className="grid size-10 place-items-center rounded-full border border-black/8 lg:hidden"
        >
          <Menu size={19} />
        </button>
        <div>
          <p className="eyebrow">Neurological EEG</p>
          <h1 className="text-lg font-semibold tracking-tight">{title}</h1>
        </div>
        {DEMO_MODE && (
          <span className="rounded-full bg-[#fff0d0] px-2.5 py-1 font-mono text-[8px] uppercase tracking-wider text-[#7a5417]">
            ILLUSTRATIVE DATA · NOT FOR PATIENT DATA
          </span>
        )}
      </div>
      <div className="flex items-center gap-2">
        <button className="hidden h-10 items-center gap-2 rounded-full border border-black/8 bg-white px-4 text-xs text-black/45 md:flex">
          <Search size={15} /> Search workspace
        </button>
        <button className="grid size-10 place-items-center rounded-full border border-black/8 bg-white">
          <Bell size={17} />
        </button>
        <div className="hidden pl-2 text-right sm:block">
          <p className="text-xs font-semibold">{user?.name}</p>
          <p className="text-[10px] capitalize text-black/40">{user?.role}</p>
        </div>
        <button
          title="Log out"
          onClick={() => {
            void securityBackend.logout();
            logout();
            navigate("/login");
          }}
          className="grid size-10 place-items-center rounded-full hover:bg-black/5"
        >
          <LogOut size={17} />
        </button>
      </div>
    </header>
  );
}
