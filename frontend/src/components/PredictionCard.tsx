import { BrainCircuit, ShieldAlert } from "lucide-react";
import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis } from "recharts";
import type { Prediction } from "../types";

export default function PredictionCard({ prediction }: { prediction: Prediction }) {
  return (
    <article className="panel overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-black/6 p-6">
        <div>
          <p className="eyebrow">
            {prediction.id} · {prediction.recordingId}
          </p>
          <h3 className="mt-2 text-xl font-semibold">{prediction.predictedClass}</h3>
        </div>
        <span className="rounded-full bg-[#fff0d0] px-3 py-1 text-xs font-medium text-[#7a5417]">
          {prediction.reviewStatus}
        </span>
      </div>
      <div className="grid gap-6 p-6 lg:grid-cols-[1fr_260px]">
        <div className="h-40">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={prediction.scores} layout="vertical" margin={{ left: 4 }}>
              <XAxis type="number" domain={[0, 1]} hide />
              <YAxis
                type="category"
                dataKey="name"
                width={82}
                tick={{ fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <Bar dataKey="score" fill="#136f63" radius={[0, 8, 8, 0]} barSize={14} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="rounded-2xl bg-paper p-4 text-xs">
          <div className="flex gap-3">
            <BrainCircuit size={18} className="text-teal" />
            <div>
              <b>{prediction.modelName}</b>
              <p className="text-black/45">Version {prediction.modelVersion}</p>
            </div>
          </div>
          <div className="mt-5 flex gap-3">
            <ShieldAlert size={18} className="text-coral" />
            <p className="leading-relaxed text-black/55">
              Research output only. Requires qualified clinical interpretation.
            </p>
          </div>
        </div>
      </div>
    </article>
  );
}
