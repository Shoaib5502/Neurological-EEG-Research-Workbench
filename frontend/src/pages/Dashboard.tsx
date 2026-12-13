import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Clock3,
  Database,
  FileCheck2,
  Radio,
  Users,
} from "lucide-react";
import { Link } from "react-router";
import StatusCard from "../components/StatusCard";
import { demoAudit, demoReports } from "../data/demo";
import { useAsync } from "../hooks/useAsync";
import { dashboardService } from "../services/dataServices";

export default function Dashboard() {
  const { data, loading, error } = useAsync(() => dashboardService.summary(), []);
  if (loading) return <PageLoading />;
  if (error || !data) return <PageError message={error} />;
  return (
    <div className="space-y-7">
      <section className="flex flex-col justify-between gap-5 md:flex-row md:items-end">
        <div>
          <p className="eyebrow">Tuesday · 23 June 2026</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">
            Good morning, Maya.
          </h2>
          <p className="mt-2 text-sm text-black/45">
            Here is the current state of your research environment.
          </p>
        </div>
        <Link
          to="/eeg/upload"
          className="inline-flex h-11 items-center justify-center gap-2 self-start rounded-full bg-ink px-5 text-xs font-semibold text-white"
        >
          Upload recording <ArrowRight size={15} />
        </Link>
      </section>
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatusCard
          label="Research participants"
          value={data.participants.toLocaleString()}
          detail="Registered, consent-aware records"
          icon={Users}
        />
        <StatusCard
          label="EEG recordings"
          value={data.recordings.toLocaleString()}
          detail="Across all active cohorts"
          icon={Activity}
          tone="blue"
        />
        <StatusCard
          label="Predictions generated"
          value={data.predictions.toLocaleString()}
          detail={data.modelVersion}
          icon={BrainCircuit}
        />
        <StatusCard
          label="Pending reviews"
          value={data.pendingReviews}
          detail="Qualified review required"
          icon={Clock3}
          tone="coral"
        />
      </section>
      <section className="grid gap-6 xl:grid-cols-[1.45fr_0.75fr]">
        <div className="panel p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="eyebrow">Live workspace</p>
              <h3 className="mt-1 text-lg font-semibold">Recent system activity</h3>
            </div>
            <Link to="/security" className="text-xs font-semibold text-teal">
              View audit trail
            </Link>
          </div>
          <div className="mt-5 divide-y divide-black/6">
            {demoAudit.map((event) => (
              <div
                key={event.id}
                className="grid grid-cols-[34px_1fr_auto] items-center gap-3 py-4"
              >
                <span className="grid size-8 place-items-center rounded-full bg-sage text-teal">
                  <Radio size={14} />
                </span>
                <div>
                  <p className="text-xs font-semibold">{event.action}</p>
                  <p className="mt-0.5 text-[10px] text-black/40">
                    {event.actor} · {event.target}
                  </p>
                </div>
                <time className="font-mono text-[9px] text-black/35">{event.timestamp}</time>
              </div>
            ))}
          </div>
        </div>
        <div className="rounded-[1.75rem] bg-ink p-6 text-white">
          <div className="flex items-start justify-between">
            <div>
              <p className="font-mono text-[9px] uppercase tracking-wider text-lime">
                Federated learning
              </p>
              <h3 className="mt-2 text-xl font-semibold">Round 48</h3>
            </div>
            <span className="flex items-center gap-2 rounded-full bg-white/8 px-3 py-1 text-[10px]">
              <i className="size-1.5 rounded-full bg-lime" /> Active
            </span>
          </div>
          <div className="mt-12 space-y-4 text-xs">
            <Metric label="Global model" value="v2.4.1" />
            <Metric label="Connected nodes" value="3 / 4" />
            <Metric label="Aggregation" value="Collecting updates" />
          </div>
          <Link
            to="/federated"
            className="mt-8 flex items-center justify-between border-t border-white/10 pt-5 text-xs font-semibold"
          >
            Open federation console <ArrowRight size={15} />
          </Link>
        </div>
      </section>
      <section className="panel p-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="eyebrow">Document trail</p>
            <h3 className="mt-1 text-lg font-semibold">Recent reports</h3>
          </div>
          <Link to="/reports" className="text-xs font-semibold text-teal">
            All reports
          </Link>
        </div>
        <div className="mt-5 grid gap-3 lg:grid-cols-3">
          {demoReports.map((report) => (
            <Link
              to={`/reports/${report.id}`}
              key={report.id}
              className="rounded-2xl border border-black/7 p-4 hover:border-teal/35"
            >
              <FileCheck2 size={18} className="text-teal" />
              <p className="mt-5 text-sm font-semibold">{report.title}</p>
              <p className="mt-1 text-[10px] text-black/40">
                {report.brainId} · {report.createdAt}
              </p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between border-b border-white/10 pb-3">
      <span className="text-white/45">{label}</span>
      <span className="font-medium">{value}</span>
    </div>
  );
}
export function PageLoading() {
  return (
    <div className="grid min-h-[55vh] place-items-center">
      <div className="text-center">
        <Database className="mx-auto animate-pulse text-teal" />
        <p className="mt-3 text-xs text-black/40">Loading research data…</p>
      </div>
    </div>
  );
}
export function PageError({ message }: { message: string }) {
  return (
    <div className="panel p-8">
      <p className="font-semibold">Unable to load this workspace.</p>
      <p className="mt-2 text-sm text-red-700">{message}</p>
    </div>
  );
}
