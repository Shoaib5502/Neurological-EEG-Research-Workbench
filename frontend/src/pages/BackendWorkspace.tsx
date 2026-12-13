import { useEffect, useState, type FormEvent } from "react";
import { securityBackend, securityError, type SecurityUser, type PatientRow } from "../services/securityBackend";

// This experimental workspace uses actual security API results and is kept
// separate from the illustrative Figma screens until the integration is validated.
export default function BackendWorkspace() {
  const [user, setUser] = useState<SecurityUser>();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [rows, setRows] = useState<PatientRow[]>([]);
  const [detail, setDetail] = useState<unknown>();
  const [vault, setVault] = useState<Awaited<ReturnType<typeof securityBackend.vault>>>();
  const [qr, setQr] = useState<Blob>();
  const [status, setStatus] = useState<unknown>();
  const [audit, setAudit] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const clear = () => { setUser(undefined); setRows([]); setDetail(undefined); setVault(undefined); setQr(undefined); setStatus(undefined); setAudit(undefined); };
  useEffect(() => { const end = () => clear(); window.addEventListener("security-session-ended", end); return () => { window.removeEventListener("security-session-ended", end); securityBackend.clearSession(); }; }, []);
  async function run(fn: () => Promise<void>) { setBusy(true); setError(""); try { await fn(); } catch (e) { setError(securityError(e)); } finally { setBusy(false); } }
  const login = (e: FormEvent) => { e.preventDefault(); void run(async () => { try { setUser(await securityBackend.login(email, password)); } finally { setPassword(""); } }); };
  const logout = () => void run(async () => { try { await securityBackend.logout(); } finally { clear(); } });
  const load = () => void run(async () => setRows(await securityBackend.patients()));
  const create = (e: FormEvent) => { e.preventDefault(); void run(async () => { await securityBackend.createPatient(name); setName(""); setRows(await securityBackend.patients()); }); };
  useEffect(() => { if (!qr) return; const url = URL.createObjectURL(qr); setQrUrl(url); return () => URL.revokeObjectURL(url); }, [qr]);
  const [qrUrl, setQrUrl] = useState<string>();
  const download = (id: string) => void run(async () => { const blob = await securityBackend.report(id); const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = "research-report.pdf"; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); });
  return <div className="space-y-5"><div><p className="eyebrow">Experimental API integration</p><h2 className="mt-2 text-3xl font-semibold">Security backend workspace</h2><p className="mt-3 text-sm text-black/60">This page uses the security backend, not demo records. Prototype only: use test data until end-to-end security and authorization are independently verified. EEG processing remains separate and unauthenticated.</p></div>
    {error && <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">{error}</p>}
    {!user ? <form onSubmit={login} className="panel max-w-lg space-y-4 p-6"><h3 className="font-semibold">Backend sign in</h3><label className="block text-sm">Email<input required type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="username" className="mt-1 block w-full rounded-xl border p-3" /></label><label className="block text-sm">Password<input required type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" className="mt-1 block w-full rounded-xl border p-3" /></label><p className="text-xs text-black/50">Session is kept in memory; refreshing the page requires signing in again.</p><button disabled={busy} className="rounded-full bg-ink px-5 py-3 text-xs text-white disabled:opacity-40">Sign in</button></form> : <>
      <div className="panel flex flex-wrap items-center justify-between gap-3 p-5"><p className="text-sm">Signed in: {user.email} · {user.role}</p><button disabled={busy} onClick={logout} className="rounded-full border px-4 py-2 text-xs">Sign out of backend</button></div>
      <section className="panel space-y-4 p-6"><div className="flex flex-wrap items-center justify-between gap-3"><h3 className="font-semibold">Participants</h3><button disabled={busy} onClick={load} className="rounded-full bg-ink px-4 py-2 text-xs text-white">Load participants</button></div>
        {user.role !== "researcher" && <form onSubmit={create} className="flex flex-wrap gap-2"><label className="sr-only" htmlFor="participant-name">Participant name</label><input id="participant-name" value={name} onChange={e => setName(e.target.value)} placeholder="Test participant name" required className="rounded-xl border p-2 text-sm" /><button disabled={busy} className="rounded-full border px-4 py-2 text-xs">Register</button></form>}
        {rows.map(row => <div key={row.patient_id} className="flex flex-wrap items-center gap-2 border-t pt-3 text-xs"><span className="font-mono">{row.patient_id}</span>{user.role !== "researcher" && <><button disabled={busy} onClick={() => void run(async () => { setVault(undefined); setDetail(undefined); setDetail(await securityBackend.patient(row.patient_id)); })} className="rounded border px-2 py-1">Details</button>{row.brain_id && <button disabled={busy} onClick={() => void run(async () => { setDetail(undefined); setVault(undefined); setQr(undefined); setVault(await securityBackend.vault(row.brain_id!)); })} className="rounded border px-2 py-1">Report history</button>}</>}</div>)}
        {detail !== undefined && <pre className="overflow-auto whitespace-pre-wrap rounded-xl bg-paper p-4 text-xs">{JSON.stringify(detail, null, 2)}</pre>}
        {vault && <div className="space-y-2 rounded-xl bg-paper p-4 text-xs"><p>Brain ID: {vault.brain_id}</p><button disabled={busy} onClick={() => void run(async () => setQr(await securityBackend.qr(vault.brain_id)))} className="rounded border px-2 py-1">Retrieve authorized QR</button>{qr && qrUrl && <img src={qrUrl} alt="Authorized Brain ID QR code" className="h-40 w-40" />}{vault.reports.length === 0 && <p>No reports found.</p>}{vault.reports.map(r => <div key={r.report_id} className="flex flex-wrap items-center gap-2"><span>{r.report_id} · {r.review_status} · {r.created_at}</span><button disabled={busy} onClick={() => download(r.report_id)} className="rounded border px-2 py-1">Download PDF</button></div>)}</div>}
      </section>
      <section className="panel space-y-3 p-6"><h3 className="font-semibold">Federated learning</h3><button disabled={busy} onClick={() => void run(async () => { const [current, rounds] = await Promise.all([securityBackend.status(), securityBackend.rounds()]); setStatus({ current, rounds }); })} className="rounded-full border px-4 py-2 text-xs">Load backend status and rounds</button>{status !== undefined && <pre className="overflow-auto whitespace-pre-wrap rounded-xl bg-paper p-4 text-xs">{JSON.stringify(status, null, 2)}</pre>}</section>
      {user.role === "admin" && <section className="panel space-y-3 p-6"><h3 className="font-semibold">Audit events</h3><button disabled={busy} onClick={() => void run(async () => setAudit(await securityBackend.audit()))} className="rounded-full border px-4 py-2 text-xs">Load audit log</button>{audit !== undefined && <pre className="overflow-auto whitespace-pre-wrap rounded-xl bg-paper p-4 text-xs">{JSON.stringify(audit, null, 2)}</pre>}</section>}
    </>}{busy && <p role="status" className="text-sm">Contacting backend…</p>}</div>;
}
