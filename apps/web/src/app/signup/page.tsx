"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  CheckIcon,
  EnvelopeIcon,
  LockClosedIcon,
  SparklesIcon,
  UserIcon,
} from "@heroicons/react/24/outline";
import { useAuth } from "@/lib/auth";
import { humanizeAuthError, isValidEmail } from "@/lib/validation";
import { AuthBrandPanel } from "@/components/auth-brand-panel";
import { PasswordStrength } from "@/components/password-strength";

export default function SignupPage() {
  const { token, ready, signUp } = useAuth();
  const router = useRouter();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (ready && token) router.replace("/dashboard");
  }, [ready, token, router]);

  const emailOk = isValidEmail(email);
  const lengthOk = password.length >= 8;
  const matchOk = confirm.length > 0 && password === confirm;
  const canSubmit = emailOk && lengthOk && matchOk && !loading;

  async function submit() {
    setError("");
    if (!emailOk) return setError("Please enter a valid email address.");
    if (!lengthOk) return setError("Password must be at least 8 characters.");
    if (!matchOk) return setError("Passwords do not match.");

    setLoading(true);
    try {
      await signUp(email.trim(), password, fullName.trim() || undefined);
      router.replace("/dashboard");
    } catch (err) {
      setError(humanizeAuthError(err instanceof Error ? err.message : String(err)));
    } finally {
      setLoading(false);
    }
  }

  const inputCls =
    "h-11 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 text-sm text-slate-900 placeholder:text-slate-400 focus:border-mint focus:outline-none focus:ring-1 focus:ring-mint/40";

  return (
    <div className="flex min-h-screen">
      <AuthBrandPanel />

      <div className="flex w-full items-center justify-center bg-panel px-6 py-10 lg:w-1/2">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-mint">
              <SparklesIcon className="h-5 w-5 text-white" />
            </div>
            <span className="text-base font-extrabold text-slate-900">Regression Copilot</span>
          </div>

          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">Create your account</h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Set up your testing workspace in a few seconds.
          </p>

          <div className="mt-7 space-y-4">
            {/* Full name (optional) */}
            <div>
              <label className="mb-1.5 block text-sm font-semibold text-slate-700">
                Full name <span className="font-normal text-slate-400">(optional)</span>
              </label>
              <div className="relative">
                <UserIcon className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className={inputCls}
                  placeholder="Jane Doe"
                />
              </div>
            </div>

            {/* Email */}
            <div>
              <label className="mb-1.5 block text-sm font-semibold text-slate-700">Email</label>
              <div className="relative">
                <EnvelopeIcon className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className={inputCls}
                  placeholder="you@company.com"
                />
                {email.length > 0 && emailOk && (
                  <CheckIcon className="absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-mint" />
                )}
              </div>
            </div>

            {/* Password + strength */}
            <div>
              <label className="mb-1.5 block text-sm font-semibold text-slate-700">Password</label>
              <div className="relative">
                <LockClosedIcon className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className={inputCls}
                  placeholder="At least 8 characters"
                />
              </div>
              <PasswordStrength password={password} />
            </div>

            {/* Confirm */}
            <div>
              <label className="mb-1.5 block text-sm font-semibold text-slate-700">Confirm password</label>
              <div className="relative">
                <LockClosedIcon className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="password"
                  value={confirm}
                  onChange={(e) => setConfirm(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && canSubmit && submit()}
                  className={inputCls}
                  placeholder="Re-enter your password"
                />
                {confirm.length > 0 && matchOk && (
                  <CheckIcon className="absolute right-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-mint" />
                )}
              </div>
              {confirm.length > 0 && !matchOk && (
                <p className="mt-1.5 text-xs text-red-600">Passwords do not match.</p>
              )}
            </div>

            {error && (
              <p className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
                {error}
              </p>
            )}

            <button
              onClick={submit}
              disabled={!canSubmit}
              className="h-11 w-full rounded-xl bg-mint text-sm font-bold text-white shadow-lg shadow-mint/25 transition-colors hover:bg-teal-600 disabled:opacity-50"
            >
              {loading ? "Creating account…" : "Create account"}
            </button>

            <p className="text-center text-sm text-slate-500">
              Already have an account?{" "}
              <Link href="/login" className="font-bold text-mint hover:text-teal-600">
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
