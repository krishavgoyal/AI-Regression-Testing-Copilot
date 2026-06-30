"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowDownTrayIcon,
  DocumentChartBarIcon,
  DocumentTextIcon,
} from "@heroicons/react/24/outline";
import {
  api,
  downloadBlob,
  type Report,
  type TestRun,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useRuns } from "@/lib/use-runs";
import { PageTitle } from "@/components/page-title";
import { EmptyState } from "@/components/empty-state";

type ReportRow = {
  run: TestRun;
  pdf?: Report;
  json?: Report;
};

export default function ReportsPage() {
  const { token } = useAuth();
  const { runs } = useRuns(10000);
  const [rows, setRows] = useState<ReportRow[]>([]);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const completed = useMemo(
    () => runs.filter((r) => r.status === "completed"),
    [runs]
  );

  useEffect(() => {
    if (!token || completed.length === 0) {
      setRows([]);
      return;
    }
    let active = true;
    (async () => {
      const built = await Promise.all(
        completed.map(async (run) => {
          const reports = await api<Report[]>(`/test-runs/${run.id}/reports`, {}, token).catch(() => []);
          return {
            run,
            pdf: reports.find((r) => r.type === "pdf"),
            json: reports.find((r) => r.type === "json"),
          } as ReportRow;
        })
      );
      if (active) setRows(built.filter((r) => r.pdf || r.json));
    })();
    return () => {
      active = false;
    };
  }, [token, completed]);

  const [latest, ...previous] = rows;

  function fileName(run: TestRun, ext: string) {
    const host = run.target_url.replace(/^https?:\/\//, "").replace(/[^\w.-]/g, "_");
    return `regression-report-${host}.${ext}`;
  }

  return (
    <div>
      <PageTitle
        title="Reports"
        subtitle="Download professional PDF reports from your completed test runs."
      />

      {rows.length === 0 ? (
        <EmptyState
          icon={<DocumentChartBarIcon />}
          title="No reports yet"
          description="Reports are generated automatically when a test run completes."
          action={
            <Link href="/new-test" className="text-sm font-bold text-mint hover:text-teal-600">
              Start a test
            </Link>
          }
        />
      ) : (
        <div className="space-y-6">
          {/* Latest report — featured */}
          {latest && (
            <div>
              <h2 className="mb-3 text-sm font-bold text-slate-800">Latest Report</h2>
              <div className="flex flex-col gap-4 rounded-2xl border border-mint/30 bg-gradient-to-br from-mint/5 to-white p-6 shadow-sm sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-4">
                  <div className="flex h-12 w-12 flex-shrink-0 items-center justify-center rounded-xl bg-mint/15">
                    <DocumentTextIcon className="h-6 w-6 text-mint" />
                  </div>
                  <div>
                    <div className="font-bold text-slate-900">
                      {latest.run.target_url.replace(/^https?:\/\//, "")}
                    </div>
                    <p className="text-xs text-slate-500">
                      Completed{" "}
                      {new Date(
                        latest.run.completed_at ?? latest.run.created_at
                      ).toLocaleString()}{" "}
                      · {latest.run.totals?.bugs ?? 0} issues · {latest.run.totals?.pages ?? 0} pages
                    </p>
                  </div>
                </div>
                <div className="flex flex-shrink-0 items-center gap-2">
                  <Link
                    href={`/runs/${latest.run.id}`}
                    className="inline-flex h-11 items-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-600 hover:bg-slate-50"
                  >
                    View details
                  </Link>
                  {latest.pdf && (
                    <button
                      onClick={() => downloadBlob(latest.pdf!.download_url, token!, fileName(latest.run, "pdf"))}
                      className="inline-flex h-11 items-center gap-2 rounded-xl bg-mint px-5 text-sm font-bold text-white shadow-md shadow-mint/20 hover:bg-teal-600"
                    >
                      <ArrowDownTrayIcon className="h-4 w-4" />
                      Download PDF
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Previous reports */}
          {previous.length > 0 && (
            <div>
              <h2 className="mb-3 text-sm font-bold text-slate-800">Previous Reports</h2>
              <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="divide-y divide-slate-50">
                  {previous.map(({ run, pdf }) => (
                    <div
                      key={run.id}
                      className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="flex items-center gap-3">
                        <DocumentTextIcon className="h-5 w-5 flex-shrink-0 text-slate-400" />
                        <div>
                          <div className="text-sm font-semibold text-slate-800">
                            {run.target_url.replace(/^https?:\/\//, "")}
                          </div>
                          <div className="text-xs text-slate-400">
                            {new Date(run.completed_at ?? run.created_at).toLocaleDateString()} ·{" "}
                            {run.totals?.bugs ?? 0} issues
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <Link
                          href={`/runs/${run.id}`}
                          className="text-sm font-semibold text-slate-500 hover:text-slate-800"
                        >
                          Details
                        </Link>
                        {pdf && (
                          <button
                            onClick={() => downloadBlob(pdf.download_url, token!, fileName(run, "pdf"))}
                            className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 text-sm font-semibold text-slate-600 hover:bg-slate-50"
                          >
                            <ArrowDownTrayIcon className="h-3.5 w-3.5" />
                            PDF
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Advanced — JSON exports (hidden by default; no Excel in main UI) */}
          <div>
            <button
              onClick={() => setShowAdvanced((v) => !v)}
              className="text-sm font-semibold text-slate-500 hover:text-slate-800"
            >
              {showAdvanced ? "Hide" : "Show"} advanced exports
            </button>
            {showAdvanced && (
              <div className="mt-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="mb-3 text-xs text-slate-500">
                  JSON exports for automation and integrations.
                </p>
                <div className="flex flex-wrap gap-2">
                  {rows.filter((r) => r.json).length === 0 && (
                    <p className="text-sm text-slate-400">No JSON exports available.</p>
                  )}
                  {rows
                    .filter((r) => r.json)
                    .map(({ run, json }) => (
                      <button
                        key={run.id}
                        onClick={() => downloadBlob(json!.download_url, token!, fileName(run, "json"))}
                        className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                      >
                        <ArrowDownTrayIcon className="h-3.5 w-3.5" />
                        {run.target_url.replace(/^https?:\/\//, "").slice(0, 24)}
                      </button>
                    ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
