/** Turn a raw API error body (FastAPI string detail or Pydantic 422 array) into a human sentence. */
export function humanizeAuthError(raw: string): string {
  const fallback = "Something went wrong. Please try again.";
  if (!raw) return fallback;

  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return raw; // already a plain string
  }

  const detail = (parsed as { detail?: unknown })?.detail;

  // FastAPI HTTPException → { detail: "Invalid credentials" }
  if (typeof detail === "string") {
    if (/invalid credentials/i.test(detail)) return "Incorrect email or password.";
    if (/already registered/i.test(detail)) return "An account with this email already exists. Try signing in instead.";
    return detail;
  }

  // Pydantic validation → { detail: [ { type, loc, msg, ctx } ] }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { type?: string; loc?: unknown[]; msg?: string; ctx?: { min_length?: number } };
    const rawField = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : "";
    const field = rawField === "password" ? "Password" : rawField === "email" ? "Email" : "Input";

    if (first.type === "string_too_short") {
      const min = first.ctx?.min_length ?? 8;
      return `Password must be at least ${min} characters.`;
    }
    if (first.type?.includes("email") || rawField === "email") {
      return "Please enter a valid email address.";
    }
    return first.msg ? `${field}: ${first.msg}` : fallback;
  }

  return fallback;
}

export function isValidEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
}

export type StrengthLevel = 0 | 1 | 2 | 3 | 4;

export type PasswordStrength = {
  score: StrengthLevel; // 0 = empty, 1 = weak … 4 = strong
  label: string;
  /** Tailwind bg color class for filled segments. */
  color: string;
  /** Tailwind text color class for the label. */
  textColor: string;
};

/** Score a password 0–4 and label it Weak / Fair / Good / Strong. */
export function gradePassword(pw: string): PasswordStrength {
  if (!pw) return { score: 0, label: "", color: "bg-slate-200", textColor: "text-slate-400" };

  let points = 0;
  if (pw.length >= 8) points++;
  if (pw.length >= 12) points++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) points++;
  if (/\d/.test(pw)) points++;
  if (/[^A-Za-z0-9]/.test(pw)) points++;

  // Under the 8-char minimum is always Weak, regardless of variety.
  if (pw.length < 8) {
    return { score: 1, label: "Too short", color: "bg-red-500", textColor: "text-red-600" };
  }

  if (points <= 2) return { score: 1, label: "Weak", color: "bg-red-500", textColor: "text-red-600" };
  if (points === 3) return { score: 2, label: "Fair", color: "bg-amber-500", textColor: "text-amber-600" };
  if (points === 4) return { score: 3, label: "Good", color: "bg-blue-500", textColor: "text-blue-600" };
  return { score: 4, label: "Strong", color: "bg-mint", textColor: "text-mint" };
}
