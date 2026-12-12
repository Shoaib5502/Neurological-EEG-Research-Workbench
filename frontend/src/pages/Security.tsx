import { AlertTriangle, CheckCircle2, Eye, KeyRound, ShieldCheck } from "lucide-react";
import { useAsync } from "../hooks/useAsync";
import { securityService } from "../services/dataServices";
import { PageError, PageLoading } from "./Dashboard";

export default function Security() {
  const { data, loading, error } = useAsync(() => securityService.auditLogs(), []);
  if (loading) return <PageLoading />;
  if (error || !data) return <PageError message={error} />;
  return (
    <div className="space-y-6">
      <div>
        <p className="eyebrow">Administrator view</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Security posture</h2>
        <p className="mt-2 text-sm text-black/45">
          Simulated audit events. Backend security controls have not been verified.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <SecurityCard
          icon={KeyRound}
          title="Session access"
          value="Not verified"
          note="Demo login is not authentication"
        />
        <SecurityCard
          icon={ShieldCheck}
          title="Transport encryption"
          value="Not verified"
          note="No backend gateway is connected"
        />
        <SecurityCard
          icon={AlertTriangle}
          title="Access alerts"
          value="Simulated"
          note="Example event, not a live alert"
          warning
        />
      </div>
      <section className="panel overflow-hidden">
        <div className="border-b border-black/6 p-6">
          <p className="eyebrow">Access events</p>
          <h3 className="mt-1 font-semibold">Audit log</h3>
        </div>
        <div className="divide-y divide-black/6">
          {data.map((event) => (
            <div
              key={event.id}
              className="grid gap-3 p-5 sm:grid-cols-[34px_1fr_auto] sm:items-center"
            >
              <span
                className={`grid size-8 place-items-center rounded-full ${event.severity === "warning" ? "bg-[#fff0d0] text-[#8b5f15]" : "bg-sage text-teal"}`}
              >
                {event.severity === "warning" ? <AlertTriangle size={14} /> : <Eye size={14} />}
              </span>
              <div>
                <p className="text-xs font-semibold">{event.action}</p>
                <p className="mt-1 text-[10px] text-black/40">
                  {event.actor} · {event.target}
                </p>
              </div>
              <time className="font-mono text-[10px] text-black/35">{event.timestamp}</time>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
function SecurityCard({
  icon: Icon,
  title,
  value,
  note,
  warning,
}: {
  icon: typeof CheckCircle2;
  title: string;
  value: string;
  note: string;
  warning?: boolean;
}) {
  return (
    <div className="panel p-5">
      <Icon size={18} className={warning ? "text-coral" : "text-teal"} />
      <p className="mt-6 text-[10px] text-black/40">{title}</p>
      <p className="mt-1 font-semibold">{value}</p>
      <p className="mt-2 text-xs text-black/45">{note}</p>
    </div>
  );
}
