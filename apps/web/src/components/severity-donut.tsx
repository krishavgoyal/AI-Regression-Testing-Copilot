import { CheckCircleIcon } from "@heroicons/react/24/solid";

export type SeverityCounts = {
  critical: number;
  high: number;
  medium: number;
  low: number;
};

const SEGMENTS: { key: keyof SeverityCounts; label: string; color: string }[] = [
  { key: "critical", label: "Critical", color: "#dc2626" },
  { key: "high", label: "High", color: "#e85d4f" },
  { key: "medium", label: "Medium", color: "#f59e0b" },
  { key: "low", label: "Low", color: "#94a3b8" },
];

/** A lightweight pure-SVG donut chart of issue severities (no chart library). */
export function SeverityDonut({ counts }: { counts: SeverityCounts }) {
  const total = SEGMENTS.reduce((sum, s) => sum + (counts[s.key] || 0), 0);
  const radius = 54;
  const stroke = 18;
  const circumference = 2 * Math.PI * radius;

  let accumulated = 0;

  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center sm:gap-7">
      {/* Donut */}
      <div className="relative h-40 w-40 flex-shrink-0">
        <svg viewBox="0 0 140 140" className="h-full w-full -rotate-90">
          {/* Track */}
          <circle cx="70" cy="70" r={radius} fill="none" stroke="#eef2f7" strokeWidth={stroke} />
          {total > 0 ? (
            SEGMENTS.map((seg) => {
              const value = counts[seg.key] || 0;
              if (value === 0) return null;
              const length = (value / total) * circumference;
              const dash = `${length} ${circumference - length}`;
              const offset = -accumulated;
              accumulated += length;
              return (
                <circle
                  key={seg.key}
                  cx="70"
                  cy="70"
                  r={radius}
                  fill="none"
                  stroke={seg.color}
                  strokeWidth={stroke}
                  strokeDasharray={dash}
                  strokeDashoffset={offset}
                  strokeLinecap="butt"
                />
              );
            })
          ) : (
            <circle cx="70" cy="70" r={radius} fill="none" stroke="#0f9f8d" strokeWidth={stroke} />
          )}
        </svg>
        {/* Center label */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          {total > 0 ? (
            <>
              <span className="text-3xl font-extrabold leading-none text-slate-900">{total}</span>
              <span className="mt-0.5 text-[11px] font-medium uppercase tracking-wider text-slate-400">
                issues
              </span>
            </>
          ) : (
            <CheckCircleIcon className="h-9 w-9 text-mint" />
          )}
        </div>
      </div>

      {/* Legend */}
      <div className="grid w-full grid-cols-2 gap-x-6 gap-y-2.5 sm:w-auto">
        {SEGMENTS.map((seg) => (
          <div key={seg.key} className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: seg.color }} />
              <span className="text-sm text-slate-600">{seg.label}</span>
            </div>
            <span className="text-sm font-bold text-slate-900">{counts[seg.key] || 0}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
