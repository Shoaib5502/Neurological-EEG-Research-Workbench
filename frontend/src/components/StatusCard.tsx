import type { LucideIcon } from "lucide-react";
import { ArrowUpRight } from "lucide-react";

export default function StatusCard({
  label,
  value,
  detail,
  icon: Icon,
  tone = "green",
}: {
  label: string;
  value: string | number;
  detail: string;
  icon: LucideIcon;
  tone?: "green" | "coral" | "blue";
}) {
  const colors =
    tone === "coral"
      ? "bg-[#f9dfd7] text-[#a54532]"
      : tone === "blue"
        ? "bg-[#dfe7f4] text-[#34547f]"
        : "bg-sage text-teal";
  return (
    <article className="panel p-5">
      <div className="flex items-start justify-between">
        <div className={`grid size-10 place-items-center rounded-2xl ${colors}`}>
          <Icon size={18} />
        </div>
        <ArrowUpRight size={16} className="text-black/25" />
      </div>
      <p className="mt-7 text-3xl font-semibold tracking-[-0.04em]">{value}</p>
      <p className="mt-1 text-sm font-semibold">{label}</p>
      <p className="mt-2 text-xs text-black/45">{detail}</p>
    </article>
  );
}
