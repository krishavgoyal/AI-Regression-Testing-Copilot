"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import {
  ArrowRightOnRectangleIcon,
  Cog6ToothIcon,
  DocumentChartBarIcon,
  PlusCircleIcon,
  RectangleStackIcon,
  Squares2X2Icon,
  SparklesIcon,
} from "@heroicons/react/24/outline";
import { useAuth } from "@/lib/auth";

const NAV = [
  { href: "/dashboard", label: "Dashboard",    icon: Squares2X2Icon },
  { href: "/new-test",  label: "New Test",     icon: PlusCircleIcon },
  { href: "/history",   label: "Test History", icon: RectangleStackIcon },
  { href: "/reports",   label: "Reports",      icon: DocumentChartBarIcon },
  { href: "/settings",  label: "Settings",     icon: Cog6ToothIcon },
];

export function Sidebar() {
  const pathname = usePathname();
  const { email, logout } = useAuth();

  return (
    <aside className="hidden w-60 flex-shrink-0 flex-col border-r border-slate-800 bg-ink lg:flex">
      {/* Brand */}
      <div className="flex items-center gap-2.5 px-5 py-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-mint shadow-lg shadow-mint/30">
          <SparklesIcon className="h-5 w-5 text-white" />
        </div>
        <div className="leading-tight">
          <div className="text-sm font-extrabold text-white">Regression</div>
          <div className="text-sm font-extrabold text-mint">Copilot</div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 space-y-1 px-3 py-2">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + "/");
          return (
            <Link
              key={href}
              href={href}
              className={clsx(
                "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                active
                  ? "bg-mint/15 text-white"
                  : "text-slate-400 hover:bg-slate-800 hover:text-white"
              )}
            >
              <Icon className={clsx("h-5 w-5 flex-shrink-0", active && "text-mint")} />
              {label}
            </Link>
          );
        })}
      </nav>

      {/* User / logout */}
      <div className="border-t border-slate-800 p-3">
        <div className="mb-2 flex items-center gap-2.5 rounded-xl px-3 py-2">
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-slate-700 text-xs font-bold text-white">
            {(email ?? "?").slice(0, 1).toUpperCase()}
          </div>
          <div className="min-w-0">
            <div className="truncate text-xs font-semibold text-slate-200">{email ?? "Signed in"}</div>
            <div className="text-[11px] text-slate-500">QA Workspace</div>
          </div>
        </div>
        <button
          onClick={logout}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-400 transition-colors hover:bg-slate-800 hover:text-white"
        >
          <ArrowRightOnRectangleIcon className="h-5 w-5" />
          Sign out
        </button>
      </div>
    </aside>
  );
}
