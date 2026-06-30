import type { ReactElement } from "react";

type Accent = "mint" | "coral" | "amber" | "blue" | "slate" | "violet";

const ACCENT: Record<Accent, { bg: string; icon: string; value: string }> = {
  mint:   { bg: "bg-mint/10",     icon: "text-mint",      value: "text-slate-900" },
  coral:  { bg: "bg-coral/10",    icon: "text-coral",     value: "text-coral" },
  amber:  { bg: "bg-amber-100",   icon: "text-amber-500", value: "text-slate-900" },
  blue:   { bg: "bg-blue-100",    icon: "text-blue-500",  value: "text-slate-900" },
  violet: { bg: "bg-violet-100",  icon: "text-violet-500", value: "text-slate-900" },
  slate:  { bg: "bg-slate-100",   icon: "text-slate-400", value: "text-slate-900" },
};

export function MetricCard({
  icon,
  label,
  value,
  accent = "mint",
  hint,
}: {
  icon: ReactElement;
  label: string;
  value: string | number;
  accent?: Accent;
  hint?: string;
}) {
  const c = ACCENT[accent];
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md">
      <div className="flex items-start justify-between">
        <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${c.bg}`}>
          <span className={`${c.icon} [&>svg]:h-5 [&>svg]:w-5`}>{icon}</span>
        </div>
      </div>
      <div className={`mt-4 text-3xl font-extrabold leading-none ${c.value}`}>{value}</div>
      <div className="mt-1.5 text-sm font-medium text-slate-500">{label}</div>
      {hint && <div className="mt-0.5 text-xs text-slate-400">{hint}</div>}
    </div>
  );
}
