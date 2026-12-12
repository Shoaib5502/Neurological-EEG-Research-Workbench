import { Activity, AlertTriangle, CheckCircle2, SlidersHorizontal } from "lucide-react";
import EEGChart from "../components/EEGChart";

export default function EEGAnalysis() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Illustrative sample · not a patient recording</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Signal review</h2>
          <p className="mt-2 text-sm text-black/45">session_08.edf · 19 channels · 256 Hz</p>
        </div>
        <span className="flex items-center gap-2 rounded-full bg-sage px-4 py-2 text-xs font-medium text-teal">
          <CheckCircle2 size={15} /> Simulated status
        </span>
      </div>
      <section className="panel p-5 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="eyebrow">Waveform preview</p>
            <h3 className="mt-1 font-semibold">Channels Fp1, Fp2, C3</h3>
          </div>
          <button className="flex h-9 items-center gap-2 rounded-full border border-black/8 px-4 text-xs">
            <SlidersHorizontal size={14} /> Channel controls
          </button>
        </div>
        <div className="mt-5">
          <EEGChart sample />
        </div>
        <p className="mt-2 text-[10px] leading-relaxed text-black/35">
          The displayed waveform is clearly labeled sample data because the demo backend does not
          provide patient signal points. No backend signal preview is connected.
        </p>
      </section>
      <div className="grid gap-5 md:grid-cols-3">
        <Info
          icon={Activity}
          title="Signal quality"
          value="94 / 100"
          note="Illustrative value only"
        />
        <Info
          icon={CheckCircle2}
          title="Processing"
          value="Ready"
          note="Simulated processing status"
        />
        <Info
          icon={AlertTriangle}
          title="Quality notes"
          value="Minor drift"
          note="Fp2 baseline drift at 13:40"
          tone
        />
      </div>
    </div>
  );
}
function Info({
  icon: Icon,
  title,
  value,
  note,
  tone,
}: {
  icon: typeof Activity;
  title: string;
  value: string;
  note: string;
  tone?: boolean;
}) {
  return (
    <div className="panel p-5">
      <Icon size={18} className={tone ? "text-coral" : "text-teal"} />
      <p className="mt-5 text-[10px] text-black/40">{title}</p>
      <p className="mt-1 font-semibold">{value}</p>
      <p className="mt-2 text-xs text-black/45">{note}</p>
    </div>
  );
}
