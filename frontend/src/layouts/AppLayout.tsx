import { useState } from "react";
import { Outlet } from "react-router";
import Header from "../components/Header";
import Sidebar from "../components/Sidebar";

export default function AppLayout() {
  const [open, setOpen] = useState(false);
  return (
    <div className="min-h-screen">
      <Sidebar open={open} onClose={() => setOpen(false)} />
      <div className="lg:pl-[278px]">
        <Header onMenu={() => setOpen(true)} />
        <main className="mx-auto max-w-[1500px] p-5 sm:p-8">
          <div role="status" className="mb-6 rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs leading-relaxed text-amber-900"><strong>Simulation only.</strong> The backend workspace connects separately; all other pages use simulated data except the optional synthetic-only EEG engine. Do not use real patient data. Research/software development only — not a medical device; never use for diagnosis, screening, treatment, triage or patient care.</div>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
