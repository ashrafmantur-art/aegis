"use client";

import Link from "next/link";
import { useMemo } from "react";
import { Doughnut } from "react-chartjs-2";
import "@/components/charts/chart-setup";
import { UploadCloud, ShieldCheck, ShieldAlert, Files, ArrowRight } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { RiskBadge } from "@/components/ui/badge";
import { useScanList } from "@/hooks/use-scans";
import { useAuth } from "@/lib/auth-context";
import { familyLabel, formatBytes, timeAgo } from "@/lib/utils";

function StatCard({
  icon: Icon,
  label,
  value,
  accent,
}: {
  icon: React.ElementType;
  label: string;
  value: string | number;
  accent: string;
}) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4">
        <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${accent}`}>
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <p className="font-display text-2xl font-bold text-mist">{value}</p>
          <p className="text-xs text-haze">{label}</p>
        </div>
      </CardContent>
    </Card>
  );
}

export default function DashboardOverviewPage() {
  const { user } = useAuth();
  const { data, isLoading, error } = useScanList(1, 100);

  const stats = useMemo(() => {
    const items = data?.items ?? [];
    const completed = items.filter((s) => s.status === "completed");
    const benign = completed.filter((s) => s.risk_level === "benign" || s.risk_level === "low").length;
    const critical = completed.filter((s) => s.risk_level === "critical" || s.risk_level === "high").length;
    const malicious = completed.filter((s) => s.risk_level && !["benign", "low"].includes(s.risk_level)).length;

    const riskCounts: Record<string, number> = { benign: 0, low: 0, medium: 0, high: 0, critical: 0 };
    for (const s of completed) {
      if (s.risk_level && riskCounts[s.risk_level] !== undefined) riskCounts[s.risk_level] += 1;
    }

    return {
      total: data?.total ?? 0,
      benign,
      malicious,
      critical,
      riskCounts,
      recent: items.slice(0, 8),
    };
  }, [data]);

  const hasData = (data?.total ?? 0) > 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-semibold text-mist">
            Welcome back{user?.username ? `, ${user.username}` : ""}
          </h2>
          <p className="text-sm text-haze">Here&rsquo;s what your scan history looks like.</p>
        </div>
        <Link href="/dashboard/upload">
          <Button>
            <UploadCloud className="h-4 w-4" /> New scan
          </Button>
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">{error}</div>
      )}

      {!isLoading && !hasData ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-3 py-14 text-center">
            <Files className="h-10 w-10 text-haze" />
            <p className="font-display text-base font-semibold text-mist">No scans yet</p>
            <p className="max-w-sm text-sm text-haze">
              Upload a file to run it through hashing, static analysis, YARA matching, and
              classification.
            </p>
            <Link href="/dashboard/upload">
              <Button className="mt-2">
                Upload a file <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </CardContent>
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard icon={Files} label="Total scans" value={stats.total} accent="bg-signal/10 text-signal-bright" />
            <StatCard icon={ShieldCheck} label="Clean" value={stats.benign} accent="bg-emerald/10 text-emerald" />
            <StatCard icon={ShieldAlert} label="Flagged" value={stats.malicious} accent="bg-caution/10 text-caution" />
            <StatCard icon={ShieldAlert} label="High / critical" value={stats.critical} accent="bg-alarm/10 text-alarm" />
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-1">
              <CardHeader>
                <CardTitle>Risk breakdown</CardTitle>
              </CardHeader>
              <CardContent className="h-[220px]">
                <Doughnut
                  data={{
                    labels: ["Benign", "Low", "Medium", "High", "Critical"],
                    datasets: [
                      {
                        data: [
                          stats.riskCounts.benign,
                          stats.riskCounts.low,
                          stats.riskCounts.medium,
                          stats.riskCounts.high,
                          stats.riskCounts.critical,
                        ],
                        backgroundColor: ["#22E58C", "#6BF5B4", "#FFB13C", "#FB7185", "#FF4468"],
                        borderColor: "#0F1526",
                        borderWidth: 2,
                      },
                    ],
                  }}
                  options={{
                    maintainAspectRatio: false,
                    cutout: "64%",
                    plugins: {
                      legend: { position: "bottom", labels: { color: "#8B93AD", boxWidth: 10, font: { size: 10 } } },
                    },
                  }}
                />
              </CardContent>
            </Card>

            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>Recent scans</CardTitle>
                <Link href="/dashboard/history" className="text-xs text-signal-bright hover:underline">
                  View all
                </Link>
              </CardHeader>
              <CardContent className="p-0">
                <div className="divide-y divide-line">
                  {stats.recent.map((scan) => (
                    <Link
                      key={scan.id}
                      href={`/dashboard/results/${scan.id}`}
                      className="flex items-center justify-between gap-3 px-5 py-3.5 transition-colors hover:bg-abyss-2/40"
                    >
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-mist">{scan.file_name}</p>
                        <p className="text-xs text-haze">
                          {familyLabel(scan.predicted_family)} · {formatBytes(scan.file_size_bytes)} ·{" "}
                          {timeAgo(scan.created_at)}
                        </p>
                      </div>
                      <RiskBadge level={scan.risk_level} size="sm" />
                    </Link>
                  ))}
                </div>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
