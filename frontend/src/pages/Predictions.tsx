import { useState } from "react";
import { Play } from "lucide-react";
import PredictionCard from "../components/PredictionCard";
import { useAsync } from "../hooks/useAsync";
import { predictionService } from "../services/dataServices";
import { PageError, PageLoading } from "./Dashboard";

export default function Predictions() {
  const { data, loading, error, setData } = useAsync(() => predictionService.list(), []);
  const [running, setRunning] = useState(false);
  if (loading) return <PageLoading />;
  if (error || !data) return <PageError message={error} />;
  const run = async () => {
    setRunning(true);
    const result = await predictionService.run("rec-8821");
    setData([result, ...data.filter((p) => p.id !== result.id)]);
    setRunning(false);
  };
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Model-assisted review</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Prediction results</h2>
          <p className="mt-2 text-sm text-black/45">Research outputs are not clinical diagnoses.</p>
        </div>
        <button
          onClick={run}
          disabled={running}
          className="flex h-11 items-center gap-2 rounded-full bg-ink px-5 text-xs font-semibold text-white disabled:opacity-50"
        >
          <Play size={14} /> {running ? "Simulating…" : "Simulate prediction"}
        </button>
      </div>
      <div className="rounded-2xl border border-[#ecdcae] bg-[#fff8df] p-4 text-xs leading-relaxed text-[#71551b]">
        <b>Important limitation:</b> These are simulated outputs, not model results. Never use them for clinical decisions or patient care.
      </div>
      <div className="space-y-5">
        {data.map((prediction) => (
          <PredictionCard key={prediction.id} prediction={prediction} />
        ))}
      </div>
    </div>
  );
}
