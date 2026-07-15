export type TestRun = {
  id: string;
  target_url: string;
  status: "queued" | "planning" | "running" | "completed" | "failed";
  totals: Record<string, number>;
  created_at: string;
  started_at?: string | null;
  completed_at?: string | null;
};

export type Bug = {
  id: string;
  severity: string;
  title: string;
  description: string;
  expected_behavior: string;
  actual_behavior: string;
  steps_to_reproduce: string[];
  recommendation: string;
  evidence: Record<string, unknown>;
  jira_key?: string | null;
};

export type Report = {
  id: string;
  type: "pdf" | "xlsx" | "json";
  download_url: string;
};

export type Screenshot = {
  id: string;
  url: string;
  download_url: string;
};

export type ReportView = {
  runId: string;
  targetUrl: string;
  overallStatus: string;
  summary: Record<string, number | string>;
  severityDistribution: Record<string, number>;
  bugs: Array<Record<string, string | number | null>>;
  consoleErrors: Array<Record<string, string>>;
  apiFailures: Array<Record<string, unknown>>;
  recommendations: string[];
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export function apiUrl(path: string) {
  return `${API_URL}${path}`;
}

export async function api<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers
    },
    cache: "no-store"
  });
  if (!response.ok) {
    const body = await response.text();
    throw new ApiError(response.status, body || response.statusText);
  }
  return response.json() as Promise<T>;
}

/** Download an authenticated file (e.g. a PDF report) to the user's machine. */
export async function downloadBlob(path: string, token: string, filename: string): Promise<void> {
  const response = await fetch(apiUrl(path), { headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok) throw new ApiError(response.status, (await response.text()) || "Download failed");
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  const link = Object.assign(document.createElement("a"), { href, download: filename });
  link.click();
  URL.revokeObjectURL(href);
}

/** Open an authenticated file (e.g. a screenshot) in a new browser tab. */
export async function openBlob(path: string, token: string): Promise<void> {
  const response = await fetch(apiUrl(path), { headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok) throw new ApiError(response.status, (await response.text()) || "Could not open file");
  window.open(URL.createObjectURL(await response.blob()), "_blank");
}
