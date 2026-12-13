import { useMemo, useState, type FormEvent } from "react";
import { ArrowRight, Plus, Search, UserRound } from "lucide-react";
import { Link } from "react-router";
import { useAsync } from "../hooks/useAsync";
import { patientService } from "../services/dataServices";
import { PageError, PageLoading } from "./Dashboard";

export default function Patients() {
  const { data, loading, error, setData } = useAsync(() => patientService.list(), []);
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const rows = useMemo(
    () =>
      data?.filter((p) =>
        `${p.displayId} ${p.cohort}`.toLowerCase().includes(search.toLowerCase()),
      ) || [],
    [data, search],
  );
  if (loading) return <PageLoading />;
  if (error || !data) return <PageError message={error} />;
  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const patient = await patientService.create({
      ageBand: String(form.get("ageBand")),
      sex: String(form.get("sex")),
      cohort: String(form.get("cohort")),
      consent: "Pending",
    });
    setData([patient, ...data]);
    setOpen(false);
  };
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Simulated registry</p>
          <h2 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Research participants</h2>
          <p className="mt-2 text-sm text-black/45">
            {data.length} simulated participant records · changes are temporary
          </p>
        </div>
        <button
          onClick={() => setOpen(true)}
          className="flex h-11 items-center gap-2 rounded-full bg-ink px-5 text-xs font-semibold text-white"
        >
          <Plus size={15} /> Register participant
        </button>
      </div>
      <div className="panel overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-black/6 p-4 sm:flex-row sm:items-center sm:justify-between">
          <label className="flex h-10 min-w-[280px] items-center gap-2 rounded-full bg-paper px-4">
            <Search size={15} className="text-black/35" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID or cohort…"
              className="w-full bg-transparent text-xs outline-none"
            />
          </label>
          <span className="text-xs text-black/40">Showing {rows.length} records</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left">
            <thead className="eyebrow border-b border-black/6">
              <tr>
                <th className="px-6 py-4">Participant</th>
                <th>Demographics</th>
                <th>Cohort</th>
                <th>Recordings</th>
                <th>Consent</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((patient) => (
                <tr
                  key={patient.id}
                  className="border-b border-black/5 last:border-0 hover:bg-sage/25"
                >
                  <td className="px-6 py-4">
                    <div className="flex items-center gap-3">
                      <span className="grid size-9 place-items-center rounded-full bg-sage text-teal">
                        <UserRound size={16} />
                      </span>
                      <div>
                        <p className="text-xs font-semibold">{patient.displayId}</p>
                        <p className="text-[10px] text-black/35">{patient.lastActivity}</p>
                      </div>
                    </div>
                  </td>
                  <td className="text-xs text-black/55">
                    {patient.ageBand} · {patient.sex}
                  </td>
                  <td className="text-xs font-medium">{patient.cohort}</td>
                  <td className="text-xs">{patient.recordings}</td>
                  <td>
                    <span
                      className={`rounded-full px-2.5 py-1 text-[10px] ${patient.consent === "Active" ? "bg-sage text-teal" : "bg-[#fff0d0] text-[#7a5417]"}`}
                    >
                      {patient.consent}
                    </span>
                  </td>
                  <td>
                    <Link
                      to={`/patients/${patient.id}`}
                      className="grid size-8 place-items-center rounded-full border border-black/8"
                    >
                      <ArrowRight size={14} />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {open && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/35 p-5">
          <form onSubmit={create} className="panel w-full max-w-md p-6">
            <p className="eyebrow">New research record</p>
            <h3 className="mt-2 text-xl font-semibold">Register participant</h3>
            <p className="mt-2 text-xs leading-relaxed text-black/45">
              Use cohort metadata only. Do not enter direct identifiers.
            </p>
            <div className="mt-6 space-y-4">
              {["ageBand", "sex", "cohort"].map((name) => (
                <label key={name} className="block text-xs font-semibold capitalize">
                  {name.replace("ageBand", "Age band")}
                  <input
                    name={name}
                    required
                    className="mt-2 h-11 w-full rounded-xl border border-black/10 px-3 outline-none focus:border-teal"
                  />
                </label>
              ))}
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="h-10 rounded-full px-4 text-xs font-semibold"
              >
                Cancel
              </button>
              <button className="h-10 rounded-full bg-ink px-5 text-xs font-semibold text-white">
                Create record
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
