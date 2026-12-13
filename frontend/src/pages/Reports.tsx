import { ArrowRight, Download, FileText } from "lucide-react";
import { Link, useParams } from "react-router";
import { useAsync } from "../hooks/useAsync";
import type { Report } from "../types";
import { reportService } from "../services/dataServices";
import { PageError, PageLoading } from "./Dashboard";

export default function Reports() {
  const { id } = useParams();
  const state = useAsync<Report | Report[] | undefined>(() => (id ? reportService.get(id) : reportService.list()), [id]);
  if (state.loading) return <PageLoading />;
  if (state.error || !state.data) return <PageError message={state.error} />;
  if (id && !Array.isArray(state.data)) {
    const report = state.data;
    return (
      <div className="mx-auto max-w-4xl space-y-6">
        <Link to="/reports" className="text-xs font-semibold text-black/45">
          ← All reports
        </Link>
        <article className="panel p-7 sm:p-10">
          <div className="flex flex-wrap justify-between gap-5 border-b border-black/7 pb-7">
            <div>
              <p className="eyebrow">
                {report.id} · {report.brainId}
              </p>
              <h2 className="mt-3 text-3xl font-semibold tracking-tight">{report.title}</h2>
              <p className="mt-2 text-sm text-black/45">
                {report.author} · {report.createdAt}
              </p>
            </div>
            <button disabled title="PDF download is not available in this demo" className="opacity-50 flex h-10 items-center gap-2 rounded-full bg-ink px-4 text-xs font-semibold text-white">
              <Download size={14} /> PDF unavailable
            </button>
          </div>
          <div className="grid gap-8 py-8 md:grid-cols-2">
            <section>
              <p className="eyebrow">Summary</p>
              <p className="mt-4 text-sm leading-7 text-black/60">
                EEG research assessment generated from the linked recording and reviewed within the
                workbench. This demo document contains no direct patient identifiers.
              </p>
            </section>
            <section className="rounded-2xl bg-paper p-5">
              <p className="eyebrow">Review state</p>
              <p className="mt-3 font-semibold">{report.status}</p>
              <p className="mt-2 text-xs text-black/45">
                Demo report; no access event is recorded.
              </p>
            </section>
          </div>
          <footer className="border-t border-black/7 pt-6 text-[11px] leading-relaxed text-black/40">
            Research use only. This document is not a standalone diagnosis and requires qualified
            interpretation.
          </footer>
        </article>
      </div>
    );
  }
  const reports = state.data as Awaited<ReturnType<typeof reportService.list>>;
  return (
    <div className="space-y-6">
      <div>
        <p className="eyebrow">Authorized documents</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Research reports</h2>
        <p className="mt-2 text-sm text-black/45">
          Illustrative reports only; authentication and audit integration are not available.
        </p>
      </div>
      <section className="panel overflow-hidden">
        <div className="divide-y divide-black/6">
          {reports.map((report) => (
            <Link
              to={`/reports/${report.id}`}
              key={report.id}
              className="grid gap-4 p-5 hover:bg-sage/20 sm:grid-cols-[42px_1fr_auto_auto] sm:items-center"
            >
              <span className="grid size-10 place-items-center rounded-xl bg-sage text-teal">
                <FileText size={17} />
              </span>
              <div>
                <p className="text-sm font-semibold">{report.title}</p>
                <p className="mt-1 text-[10px] text-black/40">
                  {report.id} · {report.brainId} · {report.author}
                </p>
              </div>
              <span className="text-xs text-black/45">{report.createdAt}</span>
              <ArrowRight size={15} className="text-black/30" />
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
