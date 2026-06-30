"use client";

import Link from "next/link";
import { useMemo } from "react";
import {
  ArrowRightIcon,
  BugAntIcon,
  CameraIcon,
  CheckCircleIcon,
  CheckBadgeIcon,
  DocumentArrowDownIcon,
  GlobeAltIcon,
  PlusCircleIcon,
  RectangleStackIcon,
} from "@heroicons/react/24/outline";
import { useRuns } from "@/lib/use-runs";
import { useAuth } from "@/lib/auth";
import { MetricCard } from "@/components/metric-card";
import { StatusBadge } from "@/components/status-badge";
import { EmptyState } from "@/components/empty-state";
import { MetricSkeletonRow, ListSkeleton } from "@/components/skeleton";

const ACTIVE = new Set(["queued", "planning", "running"]);

export default function DashboardPage() {
  const { runs, loading } = useRuns();
  const { email } = useAuth();
  const firstName = (email ?? "there").split("@")[0].split(/[._-]/)[0];
  const greetingName = firstName.charAt(0).toUpperCase() + firstName.slice(1);

  const stats = useMemo(() => {
    const sum = (key: string) =>
      runs.reduce((acc, r) => acc + (r.totals?.[key] ?? 0), 0);
    return {
      pages: sum("pages"),
      bugs: sum("bugs"),
      screenshots: sum("screenshots"),
      completed: runs.filter((r) => r.status === "completed").length,
    };
  }, [runs]);

  const activeRun = useMemo(() => runs.find((r) => ACTIVE.has(r.status)), [runs]);
  const latestCompleted = useMemo(
    () => runs.find((r) => r.status === "completed"),
    [runs]
  );
  const recent = runs.slice(0, 5);

  return (
    <div>
      {/* Welcome banner */}
      <div className="relative mb-6 overflow-hidden rounded-2xl bg-gradient-to-br from-ink via-slate-900 to-slate-800 p-6 shadow-sm">
        <div className="pointer-events-none absolute -top-16 -right-10 h-56 w-56 rounded-full bg-mint opacity-10 blur-3xl" />
        <div className="pointer-events-none absolute bottom-0 right-24 h-32 w-32 rounded-full bg-blue-500 opacity-10 blur-3xl" />
        <div className="relative flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.15em] text-mint">Workspace overview</p>
            <h1 className="mt-1.5 text-2xl font-extrabold text-white">
              Welcome back, {greetingName}
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Here&apos;s how your website testing is going.
            </p>
          </div>
          <Link
            href="/new-test"
            className="inline-flex h-11 flex-shrink-0 items-center gap-2 rounded-xl bg-mint px-5 text-sm font-bold text-white shadow-lg shadow-mint/25 transition-colors hover:bg-teal-600"
          >
            <PlusCircleIcon className="h-5 w-5" />
            Start New Test
          </Link>
        </div>
      </div>

      {/* Metric cards — business-friendly only (no console/API errors) */}
      {loading && runs.length === 0 ? (
        <MetricSkeletonRow count={4} cols={4} />
      ) : (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard icon={<GlobeAltIcon />} label="Pages Tested" value={stats.pages} accent="mint" />
        <MetricCard
          icon={<BugAntIcon />}
          label="Visible Issues Found"
          value={stats.bugs}
          accent={stats.bugs > 0 ? "coral" : "mint"}
        />
        <MetricCard icon={<CameraIcon />} label="Screenshots" value={stats.screenshots} accent="blue" />
        <MetricCard
          icon={<CheckBadgeIcon />}
          label="Completed Runs"
          value={stats.completed}
          accent="violet"
        />
      </div>
      )}

      {/* Active test + Latest report */}
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        {/* Active test status */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <RectangleStackIcon className="h-4 w-4 text-slate-400" />
            <h2 className="text-sm font-bold text-slate-800">Active Test Status</h2>
          </div>
          {activeRun ? (
            <Link
              href={`/runs/${activeRun.id}`}
              className="block rounded-xl border border-slate-200 p-4 transition-colors hover:bg-slate-50"
            >
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="truncate text-sm font-semibold text-slate-800">
                  {activeRun.target_url.replace(/^https?:\/\//, "")}
                </span>
                <StatusBadge status={activeRun.status} />
              </div>
              <p className="text-xs text-slate-500">
                Started {new Date(activeRun.created_at).toLocaleString()}
              </p>
            </Link>
          ) : (
            <div className="flex items-center gap-3 rounded-xl bg-mint/5 p-4">
              <CheckCircleIcon className="h-8 w-8 flex-shrink-0 text-mint" />
              <div>
                <p className="text-sm font-semibold text-slate-700">No tests running</p>
                <p className="text-xs text-slate-500">Your workspace is idle and ready for a new run.</p>
              </div>
            </div>
          )}
        </div>

        {/* Latest report */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <DocumentArrowDownIcon className="h-4 w-4 text-slate-400" />
            <h2 className="text-sm font-bold text-slate-800">Latest Report</h2>
          </div>
          {latestCompleted ? (
            <div className="rounded-xl border border-slate-200 p-4">
              <div className="mb-1 truncate text-sm font-semibold text-slate-800">
                {latestCompleted.target_url.replace(/^https?:\/\//, "")}
              </div>
              <p className="mb-3 text-xs text-slate-500">
                Completed {new Date(latestCompleted.completed_at ?? latestCompleted.created_at).toLocaleDateString()}
                {" · "}
                {latestCompleted.totals?.bugs ?? 0} issues
              </p>
              <Link
                href={`/runs/${latestCompleted.id}`}
                className="inline-flex items-center gap-1.5 text-sm font-bold text-mint hover:text-teal-600"
              >
                View report & details
                <ArrowRightIcon className="h-3.5 w-3.5" />
              </Link>
            </div>
          ) : (
            <div className="flex items-center gap-3 rounded-xl bg-slate-50 p-4">
              <DocumentArrowDownIcon className="h-8 w-8 flex-shrink-0 text-slate-300" />
              <p className="text-sm text-slate-500">
                Reports appear here once your first test completes.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Recent runs */}
      <div className="mt-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-bold text-slate-800">Recent Test Runs</h2>
          {runs.length > 0 && (
            <Link href="/history" className="text-sm font-semibold text-mint hover:text-teal-600">
              View all
            </Link>
          )}
        </div>

        {recent.length > 0 ? (
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="divide-y divide-slate-50">
              {recent.map((run) => (
                <Link
                  key={run.id}
                  href={`/runs/${run.id}`}
                  className="flex items-center justify-between gap-3 px-5 py-3.5 transition-colors hover:bg-slate-50"
                >
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-slate-800">
                      {run.target_url.replace(/^https?:\/\//, "")}
                    </div>
                    <div className="text-xs text-slate-400">
                      {new Date(run.created_at).toLocaleDateString()} · {run.totals?.pages ?? 0} pages
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span
                      className={
                        (run.totals?.bugs ?? 0) > 0
                          ? "text-sm font-bold text-coral"
                          : "text-sm font-medium text-slate-400"
                      }
                    >
                      {run.totals?.bugs ?? 0} issues
                    </span>
                    <StatusBadge status={run.status} />
                  </div>
                </Link>
              ))}
            </div>
          </div>
        ) : loading ? (
          <ListSkeleton rows={3} />
        ) : (
          (
            <EmptyState
              icon={<GlobeAltIcon />}
              title="No test runs yet"
              description="Start your first autonomous test to see results and reports here."
              action={
                <Link
                  href="/new-test"
                  className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-mint px-4 text-sm font-bold text-white hover:bg-teal-600"
                >
                  <PlusCircleIcon className="h-4 w-4" />
                  Start New Test
                </Link>
              }
            />
          )
        )}
      </div>
    </div>
  );
}
