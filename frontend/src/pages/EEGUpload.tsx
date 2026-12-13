import EngineWorkflow from "../components/EngineWorkflow";
import { useRef, useState, type DragEvent } from "react";
import { CheckCircle2, FileUp, ShieldAlert, UploadCloud, X } from "lucide-react";
import { eegService } from "../services/dataServices";
import type { Recording } from "../types";

const formats = ["edf", "set", "vhdr", "bdf", "fif"];
const maxSize = 500 * 1024 * 1024;
export default function EEGUpload() {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<Recording | null>(null);
  const validate = (next?: File) => {
    if (!next) return;
    const extension = next.name.split(".").pop()?.toLowerCase() || "";
    if (!formats.includes(extension)) {
      setError(`.${extension || "unknown"} is not supported.`);
      return;
    }
    if (next.size > maxSize) {
      setError("File exceeds the 500 MB upload limit.");
      return;
    }
    setError("");
    setFile(next);
    setResult(null);
    setProgress(0);
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    validate(event.dataTransfer.files[0]);
  };
  const upload = async () => {
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    form.append("patientId", "p-001");
    const recording = await eegService.upload(form, setProgress);
    setResult(recording);
  };
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <p className="eyebrow">Demo signal intake</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Upload EEG recording</h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-black/45">
          Simulation only: no file is transferred or processed. Do not select real patient data.
        </p>
      </div>
      {import.meta.env.VITE_ENABLE_SYNTHETIC_EEG_ENGINE === "true" && <EngineWorkflow />}
      <section className="panel p-5 sm:p-8">
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={drop}
          className="grid min-h-[300px] place-items-center rounded-[1.5rem] border border-dashed border-teal/35 bg-sage/25 p-8 text-center"
        >
          <div>
            <span className="mx-auto grid size-14 place-items-center rounded-full bg-white text-teal shadow-sm">
              <UploadCloud size={24} />
            </span>
            <h3 className="mt-5 font-semibold">Drop a recording here</h3>
            <p className="mt-2 text-xs text-black/40">
              EDF, SET, VHDR, BDF or FIF · Maximum 500 MB
            </p>
            <button
              onClick={() => input.current?.click()}
              className="mt-6 h-11 rounded-full bg-ink px-5 text-xs font-semibold text-white"
            >
              Choose file
            </button>
            <input
              ref={input}
              type="file"
              accept=".edf,.set,.vhdr,.bdf,.fif"
              hidden
              onChange={(e) => validate(e.target.files?.[0])}
            />
          </div>
        </div>
        {error && (
          <div
            role="alert"
            className="mt-4 flex items-center gap-2 rounded-xl bg-red-50 p-3 text-xs text-red-700"
          >
            <ShieldAlert size={16} /> {error}
          </div>
        )}
        {file && !result && (
          <div className="mt-5 rounded-2xl border border-black/7 p-4">
            <div className="flex items-center gap-3">
              <span className="grid size-10 place-items-center rounded-xl bg-sage text-teal">
                <FileUp size={18} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold">{file.name}</p>
                <p className="mt-1 text-[10px] text-black/40">
                  {(file.size / 1024 / 1024).toFixed(2)} MB
                </p>
              </div>
              <button onClick={() => setFile(null)}>
                <X size={17} />
              </button>
            </div>
            {progress > 0 && (
              <div className="mt-4">
                <div className="h-1.5 overflow-hidden rounded-full bg-sage">
                  <div
                    className="h-full rounded-full bg-teal transition-[width]"
                    style={{ width: `${progress}%` }}
                  />
                </div>
                <p className="mt-2 text-right font-mono text-[9px] text-black/40">
                  {progress}% simulated
                </p>
              </div>
            )}
            <button
              disabled={progress > 0}
              onClick={upload}
              className="mt-4 h-10 rounded-full bg-teal px-5 text-xs font-semibold text-white disabled:opacity-40"
            >
              Simulate upload
            </button>
          </div>
        )}
        {result && (
          <div className="mt-5 flex items-start gap-3 rounded-2xl bg-sage p-5">
            <CheckCircle2 size={20} className="text-teal" />
            <div>
              <p className="text-sm font-semibold">Simulation complete — no file was uploaded</p>
              <p className="mt-1 text-xs text-black/50">
                {result.id} · {result.filename} · illustrative metadata only
              </p>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
