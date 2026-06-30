"use client";

import { useEffect, useState } from "react";
import { PhotoIcon } from "@heroicons/react/24/outline";
import { apiUrl } from "@/lib/api";

/**
 * Loads an authenticated image (the screenshot endpoint requires a Bearer
 * token, which a plain <img src> cannot send) by fetching it as a blob and
 * rendering a local object URL.
 */
export function AuthThumb({ path, token, alt }: { path: string; token: string; alt: string }) {
  const [src, setSrc] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;

    (async () => {
      try {
        const res = await fetch(apiUrl(path), { headers: { Authorization: `Bearer ${token}` } });
        if (!res.ok) throw new Error("failed");
        const blob = await res.blob();
        objectUrl = URL.createObjectURL(blob);
        if (active) setSrc(objectUrl);
      } catch {
        if (active) setFailed(true);
      }
    })();

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [path, token]);

  if (failed) {
    return (
      <div className="flex h-full w-full items-center justify-center bg-slate-100">
        <PhotoIcon className="h-7 w-7 text-slate-300" />
      </div>
    );
  }

  if (!src) {
    return <div className="h-full w-full animate-pulse bg-slate-200" />;
  }

  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt} className="h-full w-full object-cover object-top" />;
}
