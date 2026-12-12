import { useState, type FormEvent } from "react";
import { LockKeyhole, Search, ShieldCheck } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { Link } from "react-router";
import { vaultService } from "../services/dataServices";
import type { Report } from "../types";

export default function NeuroVault() {
  const [brainId, setBrainId] = useState("NV-7F3A-91C2");
  const [report, setReport] = useState<Report | null | undefined>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setReport(await vaultService.get(brainId));
    setBusy(false);
  };
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <p className="eyebrow">Privacy-preserving retrieval</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Neuro Vault</h2>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-black/45">
          Retrieve authorized research reports by Brain ID. QR codes encode only the opaque Brain
          ID—not patient data or a public report URL.
        </p>
      </div>
      <section className="grid gap-6 md:grid-cols-[1fr_0.72fr]">
        <div className="panel p-6">
          <span className="grid size-12 place-items-center rounded-2xl bg-ink text-lime">
            <LockKeyhole size={20} />
          </span>
          <h3 className="mt-8 text-xl font-semibold">Find a report</h3>
          <form onSubmit={submit} className="mt-5">
            <label className="eyebrow">Brain ID</label>
            <div className="mt-2 flex gap-2">
              <input
                value={brainId}
                onChange={(e) => setBrainId(e.target.value.toUpperCase())}
                className="h-12 min-w-0 flex-1 rounded-2xl border border-black/10 bg-paper px-4 font-mono text-xs outline-none focus:border-teal"
              />
              <button className="grid size-12 place-items-center rounded-2xl bg-teal text-white">
                <Search size={17} />
              </button>
            </div>
          </form>
          {busy && <p className="mt-5 text-xs text-black/40">Checking authorization…</p>}
          {report && (
            <div className="mt-5 rounded-2xl bg-sage p-5">
              <div className="flex items-center gap-2 text-teal">
                <ShieldCheck size={17} />
                <p className="text-xs font-semibold">Authorized record found</p>
              </div>
              <p className="mt-4 font-semibold">{report.title}</p>
              <p className="mt-1 text-[10px] text-black/40">
                {report.createdAt} · {report.status}
              </p>
              <Link
                to={`/reports/${report.id}`}
                className="mt-4 inline-block text-xs font-semibold text-teal"
              >
                Open authenticated report →
              </Link>
            </div>
          )}
          {report === undefined && (
            <p className="mt-5 text-xs text-red-700">No authorized report matches this Brain ID.</p>
          )}
        </div>
        <div className="panel grid min-h-[360px] place-items-center p-6 text-center">
          <div>
            {report ? (
              <QRCodeSVG
                value={`brain-id:${report.brainId}`}
                size={156}
                level="H"
                bgColor="#ffffff"
                fgColor="#182220"
              />
            ) : (
              <div className="mx-auto grid size-[156px] place-items-center rounded-2xl border border-dashed border-black/15 text-xs text-black/30">
                QR appears after
                <br />
                authorization
              </div>
            )}
            <p className="mt-5 font-mono text-xs font-medium">
              {report?.brainId || "OPAQUE IDENTIFIER"}
            </p>
            <p className="mt-2 text-[10px] leading-relaxed text-black/40">
              Contains no patient information
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
