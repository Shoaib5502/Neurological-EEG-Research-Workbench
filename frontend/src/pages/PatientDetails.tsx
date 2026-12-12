import { Activity, ArrowLeft, CalendarDays, FileText, ShieldCheck } from "lucide-react";
import { Link, useParams } from "react-router";
import { useAsync } from "../hooks/useAsync";
import { eegService, patientService, reportService } from "../services/dataServices";
import { PageError, PageLoading } from "./Dashboard";

export default function PatientDetails() {
  const { id = "" } = useParams();
  const state = useAsync(
    async () => ({
      patient: await patientService.get(id),
      recordings: await eegService.recordings(id),
      reports: (await reportService.list()).filter((r) => r.patientId === id),
    }),
    [id],
  );
  if (state.loading) return <PageLoading />;
  if (state.error || !state.data?.patient)
    return <PageError message={state.error || "Participant not found"} />;
  const { patient, recordings, reports } = state.data;
  return (
    <div className="space-y-6">
      <Link
        to="/patients"
        className="inline-flex items-center gap-2 text-xs font-semibold text-black/50"
      >
        <ArrowLeft size={14} /> Back to participants
      </Link>
      <section className="panel p-6">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div>
            <p className="eyebrow">Pseudonymized record</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight">{patient.displayId}</h2>
            <p className="mt-2 text-sm text-black/45">
              {patient.ageBand} · {patient.sex} · {patient.cohort}
            </p>
          </div>
          <span className="flex items-center gap-2 rounded-full bg-sage px-3 py-2 text-xs font-medium text-teal">
            <ShieldCheck size={15} /> Consent {patient.consent.toLowerCase()}
          </span>
        </div>
        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          <Mini icon={Activity} label="Recordings" value={String(patient.recordings)} />
          <Mini icon={CalendarDays} label="Last activity" value={patient.lastActivity} />
          <Mini icon={FileText} label="Reports" value={String(reports.length)} />
        </div>
      </section>
      <section className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr]">
        <div className="panel p-6">
          <p className="eyebrow">Signal history</p>
          <h3 className="mt-1 font-semibold">EEG recordings</h3>
          <div className="mt-5 divide-y divide-black/6">
            {recordings.map((r) => (
              <Link
                to={`/eeg/analysis?recording=${r.id}`}
                key={r.id}
                className="flex items-center justify-between py-4"
              >
                <div>
                  <p className="text-xs font-semibold">{r.filename}</p>
                  <p className="mt-1 text-[10px] text-black/40">
                    {r.channels} channels · {r.sampleRate} Hz · {r.duration}
                  </p>
                </div>
                <span className="rounded-full bg-sage px-3 py-1 text-[10px] capitalize text-teal">
                  {r.status}
                </span>
              </Link>
            ))}
          </div>
        </div>
        <div className="panel p-6">
          <p className="eyebrow">Documents</p>
          <h3 className="mt-1 font-semibold">Report history</h3>
          <div className="mt-5 space-y-3">
            {reports.length ? (
              reports.map((r) => (
                <Link to={`/reports/${r.id}`} key={r.id} className="block rounded-2xl bg-paper p-4">
                  <p className="text-xs font-semibold">{r.title}</p>
                  <p className="mt-1 text-[10px] text-black/40">
                    {r.createdAt} · {r.status}
                  </p>
                </Link>
              ))
            ) : (
              <p className="text-xs text-black/40">No reports available.</p>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
function Mini({
  icon: Icon,
  label,
  value,
}: {
  icon: typeof Activity;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-2xl bg-paper p-4">
      <Icon size={17} className="text-teal" />
      <p className="mt-4 text-[10px] text-black/40">{label}</p>
      <p className="mt-1 text-sm font-semibold">{value}</p>
    </div>
  );
}
