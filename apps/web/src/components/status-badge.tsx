import clsx from "clsx";

const STATUS_MAP: Record<string, { label: string; classes: string; dot: string; pulse?: boolean }> = {
  completed: { label: "Completed", classes: "bg-emerald-50 text-emerald-700 ring-emerald-200", dot: "bg-emerald-500" },
  failed:    { label: "Failed",    classes: "bg-red-50 text-red-700 ring-red-200",             dot: "bg-red-500" },
  running:   { label: "Running",   classes: "bg-blue-50 text-blue-700 ring-blue-200",          dot: "bg-blue-500", pulse: true },
  planning:  { label: "Planning",  classes: "bg-violet-50 text-violet-700 ring-violet-200",    dot: "bg-violet-500", pulse: true },
  queued:    { label: "Queued",    classes: "bg-slate-100 text-slate-600 ring-slate-200",      dot: "bg-slate-400" },
};

export function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_MAP[status] ?? {
    label: status,
    classes: "bg-slate-100 text-slate-600 ring-slate-200",
    dot: "bg-slate-400",
  };
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-inset",
        cfg.classes
      )}
    >
      <span className={clsx("h-1.5 w-1.5 flex-shrink-0 rounded-full", cfg.dot, cfg.pulse && "pulse-dot")} />
      {cfg.label}
    </span>
  );
}
