"use client";

import { useRouter } from "next/navigation";
import { ArrowRightIcon } from "@heroicons/react/24/outline";
import type { TestRun } from "@/lib/api";
import { StatusBadge } from "@/components/status-badge";

export function RunTable({ runs }: { runs: TestRun[] }) {
  const router = useRouter();

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50/80 text-xs uppercase tracking-wider text-slate-500">
              <th className="px-5 py-3 font-semibold">Website</th>
              <th className="px-5 py-3 font-semibold">Status</th>
              <th className="px-5 py-3 font-semibold text-center">Pages</th>
              <th className="px-5 py-3 font-semibold text-center">Issues</th>
              <th className="px-5 py-3 font-semibold">Date</th>
              <th className="px-5 py-3 font-semibold text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50">
            {runs.map((run) => (
              <tr
                key={run.id}
                onClick={() => router.push(`/runs/${run.id}`)}
                className="cursor-pointer transition-colors hover:bg-slate-50"
              >
                <td className="px-5 py-3.5">
                  <span className="font-semibold text-slate-800">
                    {run.target_url.replace(/^https?:\/\//, "")}
                  </span>
                </td>
                <td className="px-5 py-3.5">
                  <StatusBadge status={run.status} />
                </td>
                <td className="px-5 py-3.5 text-center font-medium text-slate-600">
                  {run.totals?.pages ?? 0}
                </td>
                <td className="px-5 py-3.5 text-center">
                  <span
                    className={
                      (run.totals?.bugs ?? 0) > 0
                        ? "font-bold text-coral"
                        : "font-medium text-slate-400"
                    }
                  >
                    {run.totals?.bugs ?? 0}
                  </span>
                </td>
                <td className="px-5 py-3.5 text-slate-500">
                  {new Date(run.created_at).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                    year: "numeric",
                  })}
                </td>
                <td className="px-5 py-3.5 text-right">
                  <span className="inline-flex items-center gap-1 text-sm font-semibold text-mint hover:text-teal-600">
                    View
                    <ArrowRightIcon className="h-3.5 w-3.5" />
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
