"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Search, ChevronLeft, ChevronRight, Files } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { RiskBadge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { useScanList } from "@/hooks/use-scans";
import { familyLabel, formatBytes, formatDate } from "@/lib/utils";

const PAGE_SIZE = 15;

export default function HistoryPage() {
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const { data, isLoading, error } = useScanList(page, PAGE_SIZE);

  const filtered = useMemo(() => {
    const items = data?.items ?? [];
    if (!query.trim()) return items;
    const q = query.toLowerCase();
    return items.filter(
      (s) =>
        s.file_name.toLowerCase().includes(q) ||
        (s.predicted_family ?? "").toLowerCase().includes(q) ||
        (s.sha256 ?? "").toLowerCase().includes(q),
    );
  }, [data, query]);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 rounded-xl border border-line bg-abyss-2/60 px-3 py-2.5">
        <Search className="h-4 w-4 text-haze" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter this page by file name, family, or SHA256…"
          className="w-full bg-transparent text-sm text-mist outline-none placeholder:text-haze/70"
        />
      </div>

      {error && (
        <div className="rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">{error}</div>
      )}

      <Card>
        {isLoading ? (
          <div className="p-10 text-center text-sm text-haze">Loading…</div>
        ) : filtered.length === 0 ? (
          <CardContent className="flex flex-col items-center gap-2 py-14 text-center">
            <Files className="h-9 w-9 text-haze" />
            <p className="text-sm text-haze">
              {data?.total === 0 ? "No scans yet." : "No scans on this page match your filter."}
            </p>
          </CardContent>
        ) : (
          <div className="divide-y divide-line">
            {filtered.map((scan) => (
              <Link
                key={scan.id}
                href={`/dashboard/results/${scan.id}`}
                className="flex flex-wrap items-center justify-between gap-3 px-5 py-4 transition-colors hover:bg-abyss-2/40"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-mist">{scan.file_name}</p>
                  <p className="mono-tabular mt-0.5 truncate text-xs text-haze">
                    {scan.sha256 ?? "—"}
                  </p>
                </div>
                <div className="flex items-center gap-4 text-xs text-haze">
                  <span>{familyLabel(scan.predicted_family)}</span>
                  <span>{formatBytes(scan.file_size_bytes)}</span>
                  <span className="hidden sm:inline">{formatDate(scan.created_at)}</span>
                  <RiskBadge level={scan.risk_level} size="sm" />
                </div>
              </Link>
            ))}
          </div>
        )}
      </Card>

      {data && data.total > PAGE_SIZE && (
        <div className="flex items-center justify-between text-sm text-haze">
          <span>
            Page {page} of {totalPages} · {data.total} total scans
          </span>
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              <ChevronLeft className="h-4 w-4" /> Prev
            </Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
