"use client";

import Link from "next/link";
import { PlusCircleIcon, RectangleStackIcon } from "@heroicons/react/24/outline";
import { useRuns } from "@/lib/use-runs";
import { PageTitle } from "@/components/page-title";
import { RunTable } from "@/components/run-table";
import { EmptyState } from "@/components/empty-state";

export default function HistoryPage() {
  const { runs, loading } = useRuns();

  return (
    <div>
      <PageTitle
        title="Test History"
        subtitle="Every test run in your workspace. Click a row to open the full details."
        action={
          <Link
            href="/new-test"
            className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-mint px-4 text-sm font-bold text-white shadow-sm shadow-mint/20 hover:bg-teal-600"
          >
            <PlusCircleIcon className="h-4 w-4" />
            New Test
          </Link>
        }
      />

      {runs.length > 0 ? (
        <RunTable runs={runs} />
      ) : (
        !loading && (
          <EmptyState
            icon={<RectangleStackIcon />}
            title="No test runs yet"
            description="Once you start a test, it will appear here with its status, pages tested, and issues found."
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
  );
}
