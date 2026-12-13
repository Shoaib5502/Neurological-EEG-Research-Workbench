import { useEffect, useState } from "react";
import { eegEngine, engineError, type EngineModel, type EngineUpload, type EnginePreprocess, type EnginePrediction } from "../services/eegEngine";

export default function EngineWorkflow() {
  const [ack, setAck] = useState(false);
  const [file, setFile] = useState<File>();
  const [models, setModels] = useState<EngineModel[]>([]);
  const [modelId, setModelId] = useState("");
  const [upload, setUpload] = useState<EngineUpload>();
  const [processed, setProcessed] = useState<EnginePreprocess>();
  const [prediction, setPrediction] = useState<EnginePrediction>();
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { let mounted = true; eegEngine.models().then((items) => { if (mounted) { setModels(items); setModelId(items[0]?.model_id || ""); } }).catch((e: unknown) => { if (mounted) setError(engineError(e)); }); return () => { mounted = false; }; }, []);
  async function run(action: () => Promise<void>) { setBusy(true); setError(""); try { await action(); } catch (e) { setError(engineError(e)); } finally { setBusy(false); } }
  const pick = (next?: File) => {
    setFile(undefined); setUpload(undefined); setProcessed(undefined); setPrediction(undefined); setProgress(0); setError("");
    if (!next) return;
    if (!/\.(edf|bdf|fif)$/i.test(next.name)) { setError("Use a standalone EDF, BDF or FIF file. Multi-file formats are not supported by this interface yet."); return; }
    if (next.size === 0 || next.size > 50 * 1024 * 1024) { setError("Choose a non-empty file no larger than the provisional 50 MiB development limit."); return; }
    setFile(next);
  };
  return <section className="panel space-y-5 p-6" aria-label="Synthetic EEG backend workflow">
    <h3 className="text-xl font-semibold">EEG engine · synthetic test only</h3>
    <p className="rounded-xl bg-amber-50 p-4 text-sm text-amber-900"><strong>Unauthenticated development service.</strong> Never upload patient recordings, names, identifiers or real credentials. The backend stores uploads. Use only locally generated synthetic recordings. Outputs are research demonstrations, not medical advice.</p>
    <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={ack} onChange={e => setAck(e.target.checked)} /> I confirm this recording is synthetic and contains no patient data.</label>
    <label className="block text-sm font-semibold">Synthetic EEG file<input type="file" accept=".edf,.bdf,.fif" disabled={busy} onChange={e => pick(e.target.files?.[0])} className="mt-2 block w-full text-sm" /></label>
    {file && <p className="text-xs">{file.name} · {(file.size / 1048576).toFixed(2)} MiB</p>}
    <button disabled={!ack || !file || busy} className="rounded-full bg-ink px-5 py-3 text-xs font-semibold text-white disabled:opacity-40" onClick={() => void run(async () => { if (!file) return; setUpload(undefined); setProcessed(undefined); setPrediction(undefined); setProgress(0); setUpload(await eegEngine.upload(file, setProgress)); })}>Upload synthetic file</button>
    {busy && progress > 0 && !upload && <p role="status" className="text-xs">Upload progress: {progress}%</p>}
    {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    {upload && <div className="rounded-xl bg-sage p-4 text-sm space-y-1"><p><strong>Recording:</strong> {upload.recording_id} · {upload.status}</p><p>{upload.metadata.n_channels ?? "—"} channels · {upload.metadata.sfreq ?? "—"} Hz · {upload.metadata.duration_seconds ?? "—"} seconds</p><p>{upload.message}</p>{upload.validation.warnings?.map((w, i) => <p key={i}>Warning: {w}</p>)}</div>}
    {upload && <button disabled={busy} className="rounded-full bg-teal px-5 py-3 text-xs text-white disabled:opacity-40" onClick={() => void run(async () => { setProcessed(undefined); setPrediction(undefined); setProcessed(await eegEngine.preprocess(upload.recording_id)); })}>Preprocess recording</button>}
    {processed && <div className="rounded-xl bg-sage p-4 text-sm"><p>{processed.status} · {processed.n_windows} windows</p><p>Bad channels: {processed.bad_channels?.join(", ") || "None reported"}</p>{processed.warnings?.map((w, i) => <p key={i}>Warning: {w}</p>)}</div>}
    {processed && <div className="space-y-3"><label className="block text-sm">Model <select value={modelId} onChange={e => setModelId(e.target.value)} className="ml-2 max-w-full rounded-lg border p-2"><option value="">Select a model</option>{models.map(m => <option key={m.model_id} value={m.model_id}>{m.model_id} · {m.task}</option>)}</select></label><button disabled={!modelId || busy} className="rounded-full bg-ink px-5 py-3 text-xs text-white disabled:opacity-40" onClick={() => void run(async () => { setPrediction(undefined); setPrediction(await eegEngine.predict(processed.recording_id, modelId)); })}>Run research prediction</button></div>}
    {busy && <p role="status" className="text-sm">Processing request…</p>}
    {prediction && <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm space-y-2"><h4 className="font-semibold">Research output · not for clinical use</h4><p>{prediction.predicted_class} · {prediction.prediction_id}</p><p>Recording {prediction.recording_id} · {prediction.model_id} v{prediction.model_version}</p><p>{prediction.timestamp} · {prediction.review_status}</p><ul>{Object.entries(prediction.class_scores).map(([name, score]) => <li key={name}>{name}: {(score * 100).toFixed(1)}%</li>)}</ul><ul>{prediction.limitations.map((v, i) => <li key={i}>{v}</li>)}</ul></div>}
  </section>;
}
