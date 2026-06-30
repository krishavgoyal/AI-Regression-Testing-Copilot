"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import {
  ArrowDownTrayIcon,
  ArrowLeftIcon,
  BugAntIcon,
  CameraIcon,
  CheckCircleIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  GlobeAltIcon,
  PlayIcon,
} from "@heroicons/react/24/outline";
import clsx from "clsx";
import {
  api,
  downloadBlob,
  openBlob,
  type Bug,
  type Report,
  type Screenshot,
  type TestRun,
} from "@/lib/api";
import { AuthThumb } from "@/components/auth-thumb";
import { useAuth } from "@/lib/auth";
import { StatusBadge } from "@/components/status-badge";
import { MetricCard } from "@/components/metric-card";
import { EmptyState } from "@/components/empty-state";
import { SeverityDonut, type SeverityCounts } from "@/components/severity-donut";

const SEV_BADGE: Record<string, string> = {
  critical: "bg-red-600 text-white",
  high: "bg-coral text-white",
  medium: "bg-amber-400 text-white",
  low: "bg-slate-400 text-white",
};

const ACTIVE = new Set(["queued", "planning", "running"]);

export default function RunDetailsPage() {
  const { token } = useAuth();
  const params = useParams<{ id: string }>();
  const runId = params.id;

  const [run, setRun] = useState<TestRun | null>(null);
  const [bugs, setBugs] = useState<Bug[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [screenshots, setScreenshots] = useState<Screenshot[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [error, setError] = useState("");

  const pdfReport = useMemo(() => reports.find((r) => r.type === "pdf"), [reports]);
  const jsonReport = useMemo(() => reports.find((r) => r.type === "json"), [reports]);

  const severityCounts = useMemo<SeverityCounts>(() => {
    const counts: SeverityCounts = { critical: 0, high: 0, medium: 0, low: 0 };
    for (const bug of bugs) {
      const key = bug.severity as keyof SeverityCounts;
      if (key in counts) counts[key] += 1;
    }
    return counts;
  }, [bugs]);

  const load = useCallback(async () => {
    if (!token) return;
    try {
      const runs = await api<TestRun[]>("/test-runs", {}, token);
      const current = runs.find((r) => r.id === runId) ?? null;
      setRun(current);
      const [b, r, s] = await Promise.all([
        api<Bug[]>(`/test-runs/${runId}/bugs`, {}, token).catch(() => []),
        api<Report[]>(`/test-runs/${runId}/reports`, {}, token).catch(() => []),
        api<Screenshot[]>(`/test-runs/${runId}/screenshots`, {}, token).catch(() => []),
      ]);
      setBugs(b);
      setReports(r);
      setScreenshots(s);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [token, runId]);

  useEffect(() => {
    load();
    const id = setInterval(() => {
      // Keep polling only while the run is still active.
      setRun((prev) => {
        if (prev && !ACTIVE.has(prev.status)) return prev;
        void load();
        return prev;
      });
    }, 5000);
    return () => clearInterval(id);
  }, [load]);

  async function rerun() {
    if (!run || !token) return;
    const created = await api<TestRun>(
      "/test-runs",
      {
        method: "POST",
        body: JSON.stringify({ target_url: run.target_url, exclusions: [], priority_pages: [] }),
      },
      token
    );
    window.location.href = `/runs/${created.id}`;
    void created;
  }

  const totals = run?.totals ?? {};

  if (loading && !run) {
    return <div className="py-20 text-center text-sm text-slate-400">Loading test run…</div>;
  }

  if (!run) {
    return (
      <EmptyState
        icon={<GlobeAltIcon />}
        title="Test run not found"
        description="This run may have been removed, or the link is no longer valid."
        action={
          <Link href="/history" className="text-sm font-bold text-mint hover:text-teal-600">
            Back to Test History
          </Link>
        }
      />
    );
  }

  return (
    <div>
      {/* Back link */}
      <Link
        href="/history"
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-800"
      >
        <ArrowLeftIcon className="h-4 w-4" />
        Test History
      </Link>

      {/* Run header */}
      <div className="mb-6 flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3.5">
          <div className="flex h-11 w-11 flex-shrink-0 items-center justify-center rounded-xl bg-mint/10">
            <GlobeAltIcon className="h-6 w-6 text-mint" />
          </div>
          <div className="min-w-0">
            <a
              href={run.target_url}
              target="_blank"
              rel="noreferrer"
              className="block truncate font-bold text-slate-900 hover:text-mint"
            >
              {run.target_url}
            </a>
            <p className="mt-0.5 font-mono text-xs text-slate-400">ID {run.id.slice(0, 22)}…</p>
          </div>
        </div>
        <div className="flex items-center gap-2.5">
          <StatusBadge status={run.status} />
          <button
            onClick={rerun}
            className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-ink px-3.5 text-sm font-semibold text-white hover:bg-slate-700"
          >
            <PlayIcon className="h-4 w-4" />
            Re-run
          </button>
        </div>
      </div>

      {/* Summary metrics */}
      <div className="grid grid-cols-3 gap-4">
        <MetricCard icon={<GlobeAltIcon />} label="Pages Tested" value={totals.pages ?? 0} accent="mint" />
        <MetricCard
          icon={<BugAntIcon />}
          label="Visible Issues"
          value={totals.bugs ?? 0}
          accent={(totals.bugs ?? 0) > 0 ? "coral" : "mint"}
        />
        <MetricCard icon={<CameraIcon />} label="Screenshots" value={totals.screenshots ?? 0} accent="blue" />
      </div>

      {error && (
        <p className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">{error}</p>
      )}

      {/* Report download */}
      <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-1 text-sm font-bold text-slate-800">Report</h2>
        <p className="mb-4 text-xs text-slate-400">
          A complete, client-ready PDF of everything the copilot tested on this run.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          {pdfReport ? (
            <button
              onClick={() => downloadBlob(pdfReport.download_url, token!, "regression-report.pdf")}
              className="inline-flex h-11 items-center gap-2 rounded-xl bg-mint px-5 text-sm font-bold text-white shadow-md shadow-mint/20 hover:bg-teal-600"
            >
              <ArrowDownTrayIcon className="h-4 w-4" />
              Download PDF Report
            </button>
          ) : (
            <div className="inline-flex h-11 items-center gap-2 rounded-xl border border-dashed border-slate-300 px-5 text-sm text-slate-400">
              {ACTIVE.has(run.status) ? "PDF will be ready when the test completes" : "No PDF report available"}
            </div>
          )}

          <button
            onClick={() => setShowAdvanced((v) => !v)}
            className="inline-flex h-11 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-600 hover:bg-slate-50"
          >
            Advanced
            {showAdvanced ? <ChevronUpIcon className="h-3.5 w-3.5" /> : <ChevronDownIcon className="h-3.5 w-3.5" />}
          </button>
        </div>

        {showAdvanced && (
          <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
            <p className="mb-2 text-xs font-semibold text-slate-600">Developer export</p>
            {jsonReport ? (
              <button
                onClick={() => downloadBlob(jsonReport.download_url, token!, "regression-report.json")}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 text-sm font-semibold text-slate-600 hover:bg-white"
              >
                <ArrowDownTrayIcon className="h-3.5 w-3.5" />
                Download JSON
              </button>
            ) : (
              <p className="text-sm text-slate-400">JSON export is not ready yet.</p>
            )}
          </div>
        )}
      </div>

      {/* Severity breakdown graphic */}
      {bugs.length > 0 && (
        <div className="mt-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-5 text-sm font-bold text-slate-800">Issue Severity Breakdown</h2>
          <SeverityDonut counts={severityCounts} />
        </div>
      )}

      {/* Bug list */}
      <div className="mt-6">
        <div className="mb-3 flex items-center gap-2">
          <BugAntIcon className="h-4 w-4 text-slate-400" />
          <h2 className="text-sm font-bold text-slate-800">Visible Issues</h2>
          {bugs.length > 0 && (
            <span className="rounded-full bg-coral/15 px-2 py-0.5 text-xs font-bold text-coral">{bugs.length}</span>
          )}
        </div>

        {bugs.length > 0 ? (
          <div className="space-y-3">
            {bugs.map((bug) => (
              <article key={bug.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="mb-2 flex flex-wrap items-start gap-2">
                  <span
                    className={clsx(
                      "rounded-md px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-widest",
                      SEV_BADGE[bug.severity] ?? "bg-slate-200 text-slate-600"
                    )}
                  >
                    {bug.severity}
                  </span>
                  <h3 className="text-sm font-bold text-slate-800">{bug.title}</h3>
                </div>
                <p className="mb-3 text-sm leading-relaxed text-slate-600">{bug.description}</p>
                {bug.recommendation && (
                  <div className="flex items-start gap-2 rounded-xl bg-mint/5 px-3.5 py-2.5">
                    <CheckCircleIcon className="mt-0.5 h-4 w-4 flex-shrink-0 text-mint" />
                    <p className="text-sm text-slate-600">
                      <span className="font-semibold text-slate-700">Suggested fix: </span>
                      {bug.recommendation}
                    </p>
                  </div>
                )}
              </article>
            ))}
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
            <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-mint/10">
              <CheckCircleIcon className="h-6 w-6 text-mint" />
            </div>
            <p className="text-sm font-semibold text-slate-600">
              {ACTIVE.has(run.status) ? "Testing in progress…" : "No visible issues found"}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {ACTIVE.has(run.status)
                ? "Issues will appear here as the copilot inspects each page."
                : "Every page the copilot checked looked healthy."}
            </p>
          </div>
        )}
      </div>

      {/* Screenshot gallery */}
      {screenshots.length > 0 && (
        <div className="mt-6">
          <div className="mb-3 flex items-center gap-2">
            <CameraIcon className="h-4 w-4 text-slate-400" />
            <h2 className="text-sm font-bold text-slate-800">Screenshots</h2>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-bold text-slate-500">
              {screenshots.length}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {screenshots.map((ss, idx) => (
              <button
                key={ss.id}
                onClick={() => openBlob(ss.download_url, token!)}
                className="group relative aspect-video overflow-hidden rounded-xl border border-slate-200 bg-slate-100 shadow-sm transition-shadow hover:shadow-md"
              >
                <AuthThumb path={ss.download_url} token={token!} alt={`Screenshot ${idx + 1}`} />
                <span className="absolute bottom-1.5 left-1.5 rounded-md bg-black/60 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                  Shot {idx + 1}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
