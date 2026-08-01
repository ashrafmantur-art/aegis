"use client";

import { usePathname } from "next/navigation";
import { Bell, Search } from "lucide-react";

const TITLES: Record<string, { title: string; subtitle: string }> = {
  "/dashboard": { title: "Overview", subtitle: "Your detection activity at a glance" },
  "/dashboard/upload": { title: "Upload", subtitle: "Submit a file for static analysis" },
  "/dashboard/history": { title: "Scan History", subtitle: "Every file you've submitted" },
  "/dashboard/analytics": { title: "Analytics", subtitle: "Trends across your scan history" },
  "/dashboard/threat-intelligence": {
    title: "Threat Intelligence",
    subtitle: "Malware families this engine detects",
  },
  "/dashboard/reports": { title: "Reports", subtitle: "Export analysis reports as PDF" },
  "/dashboard/logs": { title: "Activity Logs", subtitle: "Audit trail of scan events" },
  "/dashboard/settings": { title: "Settings", subtitle: "Account and application preferences" },
  "/dashboard/profile": { title: "Profile", subtitle: "Your account details" },
  "/dashboard/admin": { title: "Admin", subtitle: "Users, system stats, and platform-wide scans" },
};

export function Topbar() {
  const pathname = usePathname();
  const base = Object.keys(TITLES).find((k) => pathname === k || pathname.startsWith(k + "/"));
  const meta = (base && TITLES[base]) || { title: "AI Based Malware Detection", subtitle: "" };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-line bg-void/70 px-6 backdrop-blur-xl">
      <div>
        <h1 className="font-display text-base font-semibold text-mist">{meta.title}</h1>
        <p className="text-xs text-haze">{meta.subtitle}</p>
      </div>
      <div className="flex items-center gap-3">
        <div className="hidden items-center gap-2 rounded-xl border border-line bg-abyss-2/60 px-3 py-2 text-xs text-haze sm:flex">
          <Search className="h-3.5 w-3.5" />
          <span>Search scans…</span>
        </div>
        <button className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-line text-haze transition-colors hover:text-mist">
          <Bell className="h-4 w-4" />
        </button>
      </div>
    </header>
  );
}
