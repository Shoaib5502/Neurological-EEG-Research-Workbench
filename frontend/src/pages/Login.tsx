import { useState, type FormEvent } from "react";
import { Activity, ArrowRight, LockKeyhole, ShieldCheck } from "lucide-react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";
import { useAuth } from "../contexts/AuthContext";
import { DEMO_MODE } from "../services/api";

export default function Login() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (isAuthenticated) return <Navigate to="/" replace />;
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      navigate((location.state as { from?: string })?.from || "/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <main className="grid min-h-screen lg:grid-cols-[1.08fr_0.92fr]">
      <section className="relative hidden overflow-hidden bg-ink p-12 text-white lg:flex lg:flex-col">
        <div className="absolute -right-24 top-20 size-[430px] rounded-full bg-teal/45 blur-3xl" />
        <div className="absolute -bottom-36 left-10 size-[380px] rounded-full bg-lime/20 blur-3xl" />
        <div className="relative flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-full bg-lime text-ink">
            <Activity size={18} />
          </span>
          <span className="font-semibold">NeuroWorkbench</span>
        </div>
        <div className="relative my-auto max-w-xl">
          <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-lime">
            Connected research environment
          </p>
          <h1 className="mt-6 text-5xl font-semibold leading-[1.05] tracking-[-0.055em] xl:text-6xl">
            Signals become insight when context stays intact.
          </h1>
          <p className="mt-7 max-w-md text-base leading-relaxed text-white/55">
            A prototype workbench for EEG research, collaborative review, and illustrative model
            outputs.
          </p>
        </div>
        <div className="relative grid grid-cols-3 gap-4 border-t border-white/10 pt-6 text-xs text-white/45">
          <span>Live authentication</span>
          <span>Illustrative data</span>
          <span>Research use only</span>
        </div>
      </section>
      <section className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md">
          <div className="mb-10 flex items-center gap-3 lg:hidden">
            <span className="grid size-10 place-items-center rounded-full bg-ink text-lime">
              <Activity size={18} />
            </span>
            <b>NeuroWorkbench</b>
          </div>
          <p className="eyebrow">Authorized access</p>
          <h2 className="mt-3 text-4xl font-semibold tracking-[-0.045em]">Welcome back.</h2>
          <p className="mt-3 text-sm leading-relaxed text-black/45">
            Sign in to continue to the neurological EEG research workbench.
          </p>
          {DEMO_MODE && (
            <div className="mt-6 rounded-2xl border border-[#ecdcae] bg-[#fff8df] p-4 text-xs text-[#71551b]">
              <b>Live sign-in · illustrative data</b>
              <p className="mt-1 opacity-75">
                Sign-in is validated against the security backend, so use a real
                backend account. Passwords must be at least 12 characters.
                Dashboard lists still show illustrative demo data; open the
                backend workspace for live records. Do not enter real patient data.
              </p>
            </div>
          )}
          <form onSubmit={submit} className="mt-8 space-y-5">
            <label className="block text-xs font-semibold">
              Work email
              <input
                required
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-2 h-13 w-full rounded-2xl border border-black/10 bg-white px-4 text-sm outline-none focus:border-teal"
              />
            </label>
            <label className="block text-xs font-semibold">
              Password
              <input
                required
                minLength={12}
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-2 h-13 w-full rounded-2xl border border-black/10 bg-white px-4 text-sm outline-none focus:border-teal"
              />
            </label>
            <div className="flex items-center justify-between text-xs">
              <label className="flex items-center gap-2 text-black/55">
                <input type="checkbox" /> Keep this tab active
              </label>
              <button type="button" className="font-semibold text-teal">
                Forgot password?
              </button>
            </div>
            {error && (
              <p role="alert" className="text-xs text-red-700">
                {error}
              </p>
            )}
            <button
              disabled={busy}
              className="flex h-13 w-full items-center justify-center gap-2 rounded-2xl bg-ink text-sm font-semibold text-white hover:-translate-y-0.5 disabled:opacity-50"
            >
              {busy ? "Signing in…" : "Enter workbench"}
              <ArrowRight size={16} />
            </button>
          </form>
          <p className="mt-5 text-center text-xs text-black/60">Need real backend test data? <Link to="/live" className="font-semibold text-teal">Open backend workspace</Link></p>
          <div className="mt-8 flex items-center gap-3 text-[11px] leading-relaxed text-black/40">
            <ShieldCheck size={22} />
            <span>Sign-in is validated by the security backend. Dashboard data is illustrative.</span>
            <LockKeyhole size={18} />
          </div>
        </div>
      </section>
    </main>
  );
}
