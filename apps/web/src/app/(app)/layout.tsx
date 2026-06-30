"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { SparklesIcon } from "@heroicons/react/24/outline";
import { useAuth } from "@/lib/auth";
import { AppShell } from "@/components/app-shell";

export default function AppGroupLayout({ children }: { children: React.ReactNode }) {
  const { token, ready } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (ready && !token) router.replace("/login");
  }, [ready, token, router]);

  // While hydrating localStorage, or before a redirect lands, show a splash.
  if (!ready || !token) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-panel">
        <div className="flex flex-col items-center gap-3 text-slate-400">
          <div className="flex h-12 w-12 animate-pulse items-center justify-center rounded-2xl bg-mint/15">
            <SparklesIcon className="h-6 w-6 text-mint" />
          </div>
          <span className="text-sm font-medium">Loading workspace…</span>
        </div>
      </div>
    );
  }

  return <AppShell>{children}</AppShell>;
}
