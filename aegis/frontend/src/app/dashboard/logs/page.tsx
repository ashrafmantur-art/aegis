"use client";

import { useMemo } from "react";
import { UploadCloud, ScrollText } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useScanList } from "@/hooks/use-scans";
import { formatDate } from "@/lib/utils";
import type { ScanStatus } from "@/lib/types";

interface LogEvent {
  id: string;
  fileName: string;
  timestamp: string;
  status: ScanStatus;
}

/**
 * Built entirely from real ScanResult records -- each scan contributes one
 * "submitted" event using its real created_at timestamp and current
 * status. The list endpoint doesn't expose completed_at, so we don't
 * fabricate separate completion events; status alone (real, from the API)
 * tells you where each scan landed.
 */
export default function LogsPage() {
  const { data, isLoading, error } = useScanList(1, 200);

  const events = useMemo<LogEvent[]>(() => {
    const items = data?.items ?? [];
    return items
      .map((s) => ({ id: s.id, fileName: s.file_name, timestamp: s.created_at, status: s.status }))
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime());
  }, [data]);

  if (isLoading) return <div className="p-10 text-center text-sm text-haze">Loading…</div>;
  if (error) return <div className="rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">{error}</div>;

  return (
    <Card>
      {events.length === 0 ? (
        <CardContent className="flex flex-col items-center gap-2 py-14 text-center">
          <ScrollText className="h-9 w-9 text-haze" />
          <p className="text-sm text-haze">No activity yet.</p>
        </CardContent>
      ) : (
        <div className="divide-y divide-line">
          {events.map((evt) => (
            <div key={evt.id} className="flex items-center gap-3 px-5 py-3.5">
              <UploadCloud className="h-4 w-4 shrink-0 text-signal-bright" />
              <p className="flex-1 truncate text-sm text-mist">
                <span className="text-haze">File submitted: </span>
                {evt.fileName}
              </p>
              <Badge className="capitalize">{evt.status}</Badge>
              <span className="shrink-0 text-xs text-haze">{formatDate(evt.timestamp)}</span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
