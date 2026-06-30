import { SparklesIcon } from "@heroicons/react/24/outline";

/** Left-hand marketing panel shared by the sign-in and sign-up screens. */
export function AuthBrandPanel() {
  return (
    <div className="relative hidden w-1/2 flex-col justify-between overflow-hidden bg-gradient-to-br from-ink via-slate-900 to-slate-800 p-12 lg:flex">
      <div className="pointer-events-none absolute -top-20 -right-16 h-80 w-80 rounded-full bg-mint opacity-10 blur-3xl" />

      <div className="relative flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-mint shadow-lg shadow-mint/30">
          <SparklesIcon className="h-6 w-6 text-white" />
        </div>
        <span className="text-lg font-extrabold text-white">Regression Copilot</span>
      </div>

      <div className="relative">
        <h2 className="text-3xl font-extrabold leading-tight text-white">
          Test any website,
          <br />
          automatically.
        </h2>
        <p className="mt-4 max-w-md leading-relaxed text-slate-400">
          The copilot logs in, crawls every page, tests every interactive feature, and delivers a
          professional report — no manual effort.
        </p>
        <div className="mt-8 flex flex-wrap gap-2">
          {["Autonomous crawl", "AI issue analysis", "PDF reports"].map((f) => (
            <span
              key={f}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-800/60 px-3 py-1 text-xs text-slate-300"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-mint" />
              {f}
            </span>
          ))}
        </div>
      </div>

      <div className="relative text-xs text-slate-500">© 2026 AI Regression Testing Copilot</div>
    </div>
  );
}
