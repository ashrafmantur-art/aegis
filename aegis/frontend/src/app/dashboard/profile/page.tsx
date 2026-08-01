"use client";

import { useMemo } from "react";
import Link from "next/link";
import { Mail, KeyRound, ShieldCheck, Files, Calendar } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { RiskBadge } from "@/components/ui/badge";
import { useAuth } from "@/lib/auth-context";
import { useScanList } from "@/hooks/use-scans";
import { familyLabel, formatDate, timeAgo } from "@/lib/utils";

function initials(name: string | null | undefined, username: string | undefined): string {
  const source = (name && name.trim()) || username || "?";
  const parts = source.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function ProfilePage() {
  const { user } = useAuth();
  // Same real /scan/ list used elsewhere -- profile stats are derived from
  // it, not a separate fabricated summary endpoint.
  const { data } = useScanList(1, 200);

  const stats = useMemo(() => {
    const items = data?.items ?? [];
    const completed = items.filter((s) => s.status === "completed");
    const flagged = completed.filter((s) => s.risk_level && !["benign", "low"].includes(s.risk_level));
    const mostRecent = items[0];
    return {
      total: data?.total ?? 0,
      completed: completed.length,
      flagged: flagged.length,
      mostRecent,
    };
  }, [data]);

  return (
    <div className="max-w-2xl space-y-4">
      <Card>
        <CardContent className="flex flex-col items-center gap-4 py-8 text-center sm:flex-row sm:text-left">
          <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-signal to-ultraviolet font-display text-2xl font-bold text-white shadow-glow">
            {initials(user?.full_name, user?.username)}
          </div>
          <div className="min-w-0 flex-1">
            <p className="font-display text-xl font-bold text-mist">
              {user?.full_name || user?.username}
            </p>
            <p className="mt-0.5 flex items-center justify-center gap-1.5 text-sm text-haze sm:justify-start">
              <Mail className="h-3.5 w-3.5" /> {user?.email}
            </p>
            <div className="mt-3 flex flex-wrap items-center justify-center gap-2 sm:justify-start">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-abyss-2/60 px-3 py-1 text-xs font-medium capitalize text-mist">
                <ShieldCheck className="h-3.5 w-3.5 text-signal-bright" /> {user?.role}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-abyss-2/60 px-3 py-1 text-xs font-medium text-haze">
                <Calendar className="h-3.5 w-3.5" /> Member since {formatDate(user?.created_at)}
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-3 gap-4">
        <Card>
          <CardContent className="py-4 text-center">
            <p className="font-display text-2xl font-bold text-mist">{stats.total}</p>
            <p className="text-xs text-haze">Total scans</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="py-4 text-center">
            <p className="font-display text-2xl font-bold text-mist">{stats.completed}</p>
            <p className="text-xs text-haze">Completed</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="py-4 text-center">
            <p className="font-display text-2xl font-bold text-alarm">{stats.flagged}</p>
            <p className="text-xs text-haze">Flagged</p>
          </CardContent>
        </Card>
      </div>

      {stats.mostRecent && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Files className="h-4 w-4" /> Most recent scan
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Link
              href={`/dashboard/results/${stats.mostRecent.id}`}
              className="flex items-center justify-between gap-3 rounded-lg bg-abyss-2/50 px-4 py-3 transition-colors hover:bg-abyss-2/80"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-mist">{stats.mostRecent.file_name}</p>
                <p className="text-xs text-haze">
                  {familyLabel(stats.mostRecent.predicted_family)} · {timeAgo(stats.mostRecent.created_at)}
                </p>
              </div>
              <RiskBadge level={stats.mostRecent.risk_level} size="sm" />
            </Link>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardContent className="flex items-center justify-between gap-3 py-4">
          <div className="flex items-center gap-2 text-sm text-mist">
            <KeyRound className="h-4 w-4 text-haze" /> Password & security
          </div>
          <Link href="/dashboard/settings">
            <Button variant="secondary" size="sm">
              Manage in Settings
            </Button>
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
