"use client";

import { useEffect, useState } from "react";
import { api, type TestRun } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Fetch the workspace's test runs and keep them fresh by polling. */
export function useRuns(pollMs = 5000) {
  const { token } = useAuth();
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    let active = true;

    async function load() {
      try {
        const data = await api<TestRun[]>("/test-runs", {}, token!);
        if (active) {
          setRuns(data);
          setError("");
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : String(err));
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    const id = setInterval(load, pollMs);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [token, pollMs]);

  return { runs, loading, error };
}
