import { useState } from "react";
import { CircleDot, Network, Play, Server } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAsync } from "../hooks/useAsync";
import { federatedService } from "../services/dataServices";
import { PageError, PageLoading } from "./Dashboard";

export default function FederatedLearning() {
  const state = useAsync(
    async () => ({
      status: await federatedService.status(),
      rounds: (await federatedService.rounds()) as {
        round: number;
        accuracy: number;
        loss: number;
      }[],
    }),
    [],
  );
  const [starting, setStarting] = useState(false);
  if (state.loading) return <PageLoading />;
  if (state.error || !state.data) return <PageError message={state.error} />;
  const { status, rounds } = state.data;
  const start = async () => {
    setStarting(true);
    await federatedService.startRound();
    setStarting(false);
  };
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Distributed model training</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Federated lab</h2>
          <p className="mt-2 text-sm text-black/45">
            All displayed clients are explicitly marked simulated or verified by the backend.
          </p>
        </div>
        <button
          onClick={start}
          disabled={starting}
          className="flex h-11 items-center gap-2 rounded-full bg-ink px-5 text-xs font-semibold text-white disabled:opacity-50"
        >
          <Play size={14} /> {starting ? "Requesting…" : "Start new round"}
        </button>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <FedCard label="Current round" value={String(status.round)} icon={Network} />
        <FedCard label="Global model" value={`v${status.modelVersion}`} icon={Server} />
        <FedCard label="Aggregation" value={status.aggregation} icon={CircleDot} />
      </div>
      <section className="grid gap-6 xl:grid-cols-[1.1fr_0.9fr]">
        <div className="panel p-6">
          <p className="eyebrow">Client network</p>
          <h3 className="mt-1 font-semibold">Participating nodes</h3>
          <div className="mt-5 divide-y divide-black/6">
            {status.clients.map((client) => (
              <div
                key={client.id}
                className="grid grid-cols-[1fr_auto] gap-4 py-4 sm:grid-cols-[1fr_auto_auto] sm:items-center"
              >
                <div className="flex items-center gap-3">
                  <span
                    className={`size-2 rounded-full ${client.status === "offline" ? "bg-black/20" : client.status === "training" ? "bg-coral" : "bg-teal"}`}
                  />
                  <div>
                    <p className="text-xs font-semibold">{client.name}</p>
                    <p className="mt-1 text-[10px] text-black/40">
                      {client.samples.toLocaleString()} samples · {client.lastSeen}
                    </p>
                  </div>
                </div>
                <span className="rounded-full bg-[#fff0d0] px-2.5 py-1 text-[9px] uppercase tracking-wider text-[#7a5417]">
                  {client.type}
                </span>
                <span className="hidden text-xs capitalize text-black/45 sm:block">
                  {client.status}
                </span>
              </div>
            ))}
          </div>
        </div>
        <div className="panel p-6">
          <p className="eyebrow">Training trend</p>
          <h3 className="mt-1 font-semibold">Recent rounds</h3>
          <div className="mt-5 h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={[...rounds].reverse()}>
                <CartesianGrid vertical={false} stroke="#e5e9e6" />
                <XAxis dataKey="round" tick={{ fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis
                  domain={[0.8, 1]}
                  tick={{ fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip />
                <Bar dataKey="accuracy" fill="#136f63" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>
    </div>
  );
}
function FedCard({
  label,
  value,
  icon: Icon,
}: {
  label: string;
  value: string;
  icon: typeof Network;
}) {
  return (
    <div className="panel p-5">
      <Icon size={18} className="text-teal" />
      <p className="mt-6 text-[10px] text-black/40">{label}</p>
      <p className="mt-1 text-lg font-semibold">{value}</p>
    </div>
  );
}
