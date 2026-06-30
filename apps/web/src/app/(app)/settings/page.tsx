"use client";

import { useRouter } from "next/navigation";
import {
  ArrowRightOnRectangleIcon,
  ServerStackIcon,
  UserCircleIcon,
} from "@heroicons/react/24/outline";
import { useAuth } from "@/lib/auth";
import { PageTitle } from "@/components/page-title";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export default function SettingsPage() {
  const { email, logout } = useAuth();
  const router = useRouter();

  function signOut() {
    logout();
    router.replace("/login");
  }

  return (
    <div>
      <PageTitle title="Settings" subtitle="Manage your workspace and account." />

      <div className="max-w-2xl space-y-5">
        {/* Account */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <UserCircleIcon className="h-5 w-5 text-mint" />
            <h2 className="text-sm font-bold text-slate-800">Account</h2>
          </div>
          <Row label="Signed in as" value={email ?? "—"} />
          <Row label="Workspace" value="QA Workspace" />
          <Row label="Plan" value="Standard" />
        </section>

        {/* Connection */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <ServerStackIcon className="h-5 w-5 text-slate-400" />
            <h2 className="text-sm font-bold text-slate-800">Connection</h2>
          </div>
          <Row label="API endpoint" value={API_URL} mono />
          <p className="mt-3 text-xs text-slate-400">
            The frontend talks to this backend API. Change it via the{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 text-[11px]">NEXT_PUBLIC_API_URL</code>{" "}
            environment variable.
          </p>
        </section>

        {/* Testing focus */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-2 text-sm font-bold text-slate-800">What this product tests</h2>
          <p className="text-sm leading-relaxed text-slate-600">
            The copilot focuses on <strong>visible frontend issues</strong> a real visitor would
            experience — broken pages, failed logins, missing images, dead buttons, and features
            that return errors. Low-level technical noise (console logs, background network codes)
            is intentionally excluded so reports stay clear and actionable.
          </p>
        </section>

        {/* Danger / session */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-1 text-sm font-bold text-slate-800">Session</h2>
          <p className="mb-4 text-xs text-slate-500">Sign out of this workspace on this device.</p>
          <button
            onClick={signOut}
            className="inline-flex h-10 items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 text-sm font-semibold text-red-600 hover:bg-red-100"
          >
            <ArrowRightOnRectangleIcon className="h-4 w-4" />
            Sign out
          </button>
        </section>
      </div>
    </div>
  );
}

function Row({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex items-center justify-between border-b border-slate-50 py-2.5 last:border-0">
      <span className="text-sm text-slate-500">{label}</span>
      <span className={`text-sm font-semibold text-slate-800 ${mono ? "font-mono text-xs" : ""}`}>
        {value}
      </span>
    </div>
  );
}
