import { useState, type FormEvent } from "react";
import { Bell, Check, UserRound } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";

export default function Settings() {
  const { user } = useAuth();
  const [saved, setSaved] = useState(false);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSaved(true);
    window.setTimeout(() => setSaved(false), 2200);
  };
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <p className="eyebrow">Personal workspace</p>
        <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Profile settings</h2>
      </div>
      <form onSubmit={submit} className="panel p-6 sm:p-8">
        <div className="flex items-center gap-4 border-b border-black/7 pb-6">
          <span className="grid size-14 place-items-center rounded-full bg-sage text-teal">
            <UserRound size={22} />
          </span>
          <div>
            <p className="font-semibold">{user?.name}</p>
            <p className="mt-1 text-xs capitalize text-black/40">{user?.role} · Demo user</p>
          </div>
        </div>
        <div className="grid gap-5 py-7 sm:grid-cols-2">
          <Field label="Display name" defaultValue={user?.name || ""} />
          <Field label="Email address" defaultValue={user?.email || ""} type="email" />
          <Field label="Organization" defaultValue="Neurological Research Lab" />
          <Field label="Preferred timezone" defaultValue="UTC +05:00" />
        </div>
        <div className="border-t border-black/7 pt-6">
          <div className="flex items-start gap-3">
            <Bell size={18} className="mt-0.5 text-teal" />
            <div className="flex-1">
              <p className="text-sm font-semibold">Review notifications</p>
              <p className="mt-1 text-xs text-black/40">
                Receive notices when predictions require qualified review.
              </p>
            </div>
            <input type="checkbox" defaultChecked className="mt-1" />
          </div>
        </div>
        <div className="mt-8 flex items-center justify-end gap-3">
          {saved && (
            <span className="flex items-center gap-1 text-xs text-teal">
              <Check size={14} /> Demo only — not saved
            </span>
          )}
          <button className="h-11 rounded-full bg-ink px-6 text-xs font-semibold text-white">
            Save preferences
          </button>
        </div>
      </form>
    </div>
  );
}
function Field({
  label,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="text-xs font-semibold">
      {label}
      <input
        {...props}
        className="mt-2 h-11 w-full rounded-xl border border-black/10 bg-paper px-3 text-sm outline-none focus:border-teal"
      />
    </label>
  );
}
