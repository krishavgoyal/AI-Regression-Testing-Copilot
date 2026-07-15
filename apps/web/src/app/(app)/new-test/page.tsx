"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  GlobeAltIcon,
  LockClosedIcon,
  PlayIcon,
  AdjustmentsHorizontalIcon,
} from "@heroicons/react/24/outline";
import { ApiError, api, type TestRun } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { PageTitle } from "@/components/page-title";

function splitLines(value: string) {
  return value.split("\n").map((l) => l.trim()).filter(Boolean);
}

export default function NewTestPage() {
  const { token, logout } = useAuth();
  const router = useRouter();

  const [targetUrl, setTargetUrl]               = useState("");
  const [testEmail, setTestEmail]               = useState("");
  const [testUsername, setTestUsername]         = useState("");
  const [testPassword, setTestPassword]         = useState("");
  const [authenticationUrl, setAuthenticationUrl] = useState("");
  const [exclusions, setExclusions]             = useState("");
  const [priorityPages, setPriorityPages]       = useState("");
  const [loading, setLoading]                   = useState(false);
  const [error, setError]                       = useState("");

  async function submit() {
    if (!token || !targetUrl.trim()) return;
    setLoading(true);
    setError("");

    const isEmail    = testEmail.includes("@");
    const emailValue = isEmail ? testEmail.trim() : "";
    const usernameValue =
      testUsername.trim() || (!isEmail ? testEmail.trim() : "");
    const hasAuth = Boolean(emailValue || usernameValue || testPassword || authenticationUrl);

    try {
      const run = await api<TestRun>(
        "/test-runs",
        {
          method: "POST",
          body: JSON.stringify({
            target_url: targetUrl.trim(),
            auth_config: hasAuth
              ? {
                  test_email: emailValue || null,
                  test_username: usernameValue || null,
                  test_password: testPassword || null,
                  authentication_url: authenticationUrl.trim() || null,
                }
              : null,
            exclusions: splitLines(exclusions),
            priority_pages: splitLines(priorityPages),
          }),
        },
        token
      );
      router.push(`/runs/${run.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        logout();
        router.replace("/login");
        return;
      }
      setError(err instanceof Error ? err.message : String(err));
      setLoading(false);
    }
  }

  const inputCls =
    "h-11 w-full rounded-xl border border-slate-300 bg-white px-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-mint focus:outline-none focus:ring-1 focus:ring-mint/40";
  const labelCls = "mb-1.5 block text-sm font-semibold text-slate-700";

  return (
    <div>
      <PageTitle
        title="New Test"
        subtitle="Point the copilot at any website. It will crawl, test, and report automatically."
      />

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Form */}
        <div className="lg:col-span-2 space-y-5">
          {/* Target */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-4 flex items-center gap-2">
              <GlobeAltIcon className="h-5 w-5 text-mint" />
              <h2 className="text-sm font-bold text-slate-800">Website</h2>
            </div>
            <label className={labelCls}>Website URL</label>
            <input
              className={inputCls}
              value={targetUrl}
              onChange={(e) => setTargetUrl(e.target.value)}
              placeholder="https://yourwebsite.com"
              onKeyDown={(e) => e.key === "Enter" && submit()}
            />
            <p className="mt-2 text-xs text-slate-400">
              The copilot starts here and discovers the rest of the site on its own.
            </p>
          </section>

          {/* Authentication */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-1 flex items-center gap-2">
              <LockClosedIcon className="h-5 w-5 text-slate-400" />
              <h2 className="text-sm font-bold text-slate-800">Login Credentials</h2>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Optional
              </span>
            </div>
            <p className="mb-4 text-xs text-slate-400">
              Provide these only if the site requires sign-in to reach the pages you want tested.
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className={labelCls}>Test Email</label>
                <input
                  className={inputCls}
                  value={testEmail}
                  onChange={(e) => setTestEmail(e.target.value)}
                  placeholder="user@example.com"
                />
              </div>
              <div>
                <label className={labelCls}>Test Username</label>
                <input
                  className={inputCls}
                  value={testUsername}
                  onChange={(e) => setTestUsername(e.target.value)}
                  placeholder="username"
                />
              </div>
              <div>
                <label className={labelCls}>Test Password</label>
                <input
                  type="password"
                  className={inputCls}
                  value={testPassword}
                  onChange={(e) => setTestPassword(e.target.value)}
                  placeholder="••••••••"
                />
              </div>
              <div>
                <label className={labelCls}>Authentication URL</label>
                <input
                  className={inputCls}
                  value={authenticationUrl}
                  onChange={(e) => setAuthenticationUrl(e.target.value)}
                  placeholder="https://site.com/login"
                />
              </div>
            </div>
          </section>

          {/* Scope */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-4 flex items-center gap-2">
              <AdjustmentsHorizontalIcon className="h-5 w-5 text-slate-400" />
              <h2 className="text-sm font-bold text-slate-800">Scope</h2>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                Optional
              </span>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className={labelCls}>Exclude URL Fragments</label>
                <textarea
                  className="min-h-24 w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-mint focus:outline-none resize-none"
                  value={exclusions}
                  onChange={(e) => setExclusions(e.target.value)}
                  placeholder={"/admin\n/logout"}
                />
                <p className="mt-1.5 text-xs text-slate-400">One fragment per line.</p>
              </div>
              <div>
                <label className={labelCls}>Priority Pages</label>
                <textarea
                  className="min-h-24 w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-mint focus:outline-none resize-none"
                  value={priorityPages}
                  onChange={(e) => setPriorityPages(e.target.value)}
                  placeholder={"/checkout\n/dashboard"}
                />
                <p className="mt-1.5 text-xs text-slate-400">Tested first. One URL per line.</p>
              </div>
            </div>
          </section>

          {error && (
            <p className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              Could not start test: {error}
            </p>
          )}
        </div>

        {/* Launch panel */}
        <aside className="lg:col-span-1">
          <div className="sticky top-24 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="text-sm font-bold text-slate-800">Ready to run</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
              The copilot will log in (if needed), crawl every page, test interactive
              features, capture screenshots, and produce a professional PDF report.
            </p>

            <ul className="mt-4 space-y-2">
              {["Autonomous page discovery", "Interactive feature testing", "Full-page screenshots", "PDF · JSON reports"].map((f) => (
                <li key={f} className="flex items-center gap-2 text-xs text-slate-600">
                  <span className="h-1.5 w-1.5 rounded-full bg-mint" />
                  {f}
                </li>
              ))}
            </ul>

            <button
              onClick={submit}
              disabled={loading || !targetUrl.trim()}
              className="mt-5 inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-mint text-sm font-bold text-white shadow-lg shadow-mint/25 transition-colors hover:bg-teal-600 disabled:opacity-50"
            >
              <PlayIcon className="h-5 w-5" />
              {loading ? "Starting…" : "Start Autonomous Test"}
            </button>

            {!targetUrl.trim() && (
              <p className="mt-2 text-center text-xs text-slate-400">Enter a website URL to begin.</p>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
