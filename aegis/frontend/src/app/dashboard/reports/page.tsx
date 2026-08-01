"use client";

import { useState } from "react";
import Link from "next/link";
import { Download, Files } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { RiskBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useScanList } from "@/hooks/use-scans";
import { scanApi, ApiError } from "@/lib/api";
import { exportScanReportPdf } from "@/lib/pdf-export";
import { familyLabel, formatDate } from "@/lib/utils";

export default function ReportsPage() {
  const { data, isLoading, error } = useScanList(1, 100);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const completed = (data?.items ?? []).filter((s) => s.status === "completed");

  async function handleDownload(id: string) {
    setDownloadingId(id);
    setDownloadError(null);
    try {
      const detail = await scanApi.get(id);
      exportScanReportPdf(detail);
    } catch (err) {
      setDownloadError(err instanceof ApiError ? err.message : "Failed to generate report.");
    } finally {
      setDownloadingId(null);
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-haze">
        Export any completed scan as a structured PDF — file identity, detection summary, YARA
        matches, MITRE mapping, and PE structure, generated from that scan&rsquo;s report data.
      </p>

      {(error || downloadError) && (
        <div className="rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">
          {error ?? downloadError}
        </div>
      )}

      <Card>
        {isLoading ? (
          <div className="p-10 text-center text-sm text-haze">Loading…</div>
        ) : completed.length === 0 ? (
          <CardContent className="flex flex-col items-center gap-2 py-14 text-center">
            <Files className="h-9 w-9 text-haze" />
            <p className="text-sm text-haze">No completed scans to report on yet.</p>
            <Link href="/dashboard/upload">
              <Button size="sm" className="mt-2">Upload a file</Button>
            </Link>
          </CardContent>
        ) : (
          <div className="divide-y divide-line">
            {completed.map((scan) => (
              <div key={scan.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-mist">{scan.file_name}</p>
                  <p className="text-xs text-haze">
                    {familyLabel(scan.predicted_family)} · {formatDate(scan.created_at)}
                  </p>
                </div>
                <RiskBadge level={scan.risk_level} size="sm" />
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => handleDownload(scan.id)}
                  isLoading={downloadingId === scan.id}
                >
                  {downloadingId !== scan.id && <Download className="h-3.5 w-3.5" />}
                  PDF
                </Button>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
