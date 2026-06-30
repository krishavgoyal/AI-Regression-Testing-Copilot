"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import {
  Cog6ToothIcon,
  DocumentChartBarIcon,
  PlusCircleIcon,
  RectangleStackIcon,
  Squares2X2Icon,
  SparklesIcon,
} from "@heroicons/react/24/outline";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: Squares2X2Icon },
  { href: "/new-test",  label: "New Test",  icon: PlusCircleIcon },
  { href: "/history",   label: "History",   icon: RectangleStackIcon },
  { href: "/reports",   label: "Reports",   icon: DocumentChartBarIcon },
  { href: "/settings",  label: "Settings",  icon: Cog6ToothIcon },
];

const TITLES: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/new-test":  "New Test",
  "/history":   "Test History",
  "/reports":   "Reports",
  "/settings":  "Settings",
};

export function Header() {
  const pathname = usePathname();
  const section =
    Object.entries(TITLES).find(([href]) => pathname.startsWith(href))?.[1] ??
    (pathname.startsWith("/runs") ? "Test Run" : "Workspace");

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 backdrop-blur">
      {/* Desktop top bar */}
      <div className="hidden items-center justify-between px-8 py-3.5 lg:flex">
        <div className="flex items-center gap-2 text-sm text-slate-400">
          <span className="font-medium text-slate-500">Workspace</span>
          <span>/</span>
          <span className="font-semibold text-slate-800">{section}</span>
        </div>
        <Link
          href="/new-test"
          className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-mint px-4 text-sm font-bold text-white shadow-sm shadow-mint/20 transition-colors hover:bg-teal-600"
        >
          <PlusCircleIcon className="h-4 w-4" />
          New Test
        </Link>
      </div>

      {/* Mobile bar with brand + horizontal nav */}
      <div className="lg:hidden">
        <div className="flex items-center gap-2.5 px-4 py-3">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-mint">
            <SparklesIcon className="h-4 w-4 text-white" />
          </div>
          <span className="text-sm font-extrabold text-slate-900">Regression Copilot</span>
        </div>
        <nav className="flex gap-1 overflow-x-auto border-t border-slate-100 px-2 py-2">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={clsx(
                  "flex flex-shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors",
                  active ? "bg-mint/10 text-mint" : "text-slate-500 hover:bg-slate-100"
                )}
              >
                <Icon className="h-4 w-4" />
                {label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
