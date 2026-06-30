import clsx from "clsx";
import { gradePassword } from "@/lib/validation";

/** Four-segment strength meter with a Weak / Fair / Good / Strong label. */
export function PasswordStrength({ password }: { password: string }) {
  const grade = gradePassword(password);
  if (!password) return null;

  return (
    <div className="mt-2">
      <div className="flex gap-1.5">
        {[1, 2, 3, 4].map((seg) => (
          <span
            key={seg}
            className={clsx(
              "h-1.5 flex-1 rounded-full transition-colors",
              seg <= grade.score ? grade.color : "bg-slate-200"
            )}
          />
        ))}
      </div>
      <div className="mt-1.5 flex items-center justify-between">
        <span className={clsx("text-xs font-semibold", grade.textColor)}>{grade.label}</span>
        <span className="text-xs text-slate-400">
          {password.length < 8 ? `${8 - password.length} more character${8 - password.length === 1 ? "" : "s"} needed` : "Minimum length met"}
        </span>
      </div>
    </div>
  );
}
