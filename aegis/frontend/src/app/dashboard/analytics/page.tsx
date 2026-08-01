"use client";

import { useMemo } from "react";
import { Bar, Line } from "react-chartjs-2";
import "@/components/charts/chart-setup";
import { CHART_PALETTE } from "@/components/charts/chart-setup";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useScanList } from "@/hooks/use-scans";
import { familyLabel } from "@/lib/utils";

const AXIS_COLOR = "#8B93AD";
const GRID_COLOR = "rgba(139,178,255,0.08)";

export default function AnalyticsPage() {
  const { data, isLoading, error } = useScanList(1, 200);

  const { familyCounts, dailyCounts, fileTypeCounts, total } = useMemo(() => {
    const items = data?.items.filter((s) => s.status === "completed") ?? [];

    const familyCounts: Record<string, number> = {};
    const fileTypeCounts: Record<string, number> = {};
    const dailyCounts: Record<string, number> = {};

    for (const s of items) {
      const family = familyLabel(s.predicted_family);
      familyCounts[family] = (familyCounts[family] ?? 0) + 1;

      const type = s.file_type?.split(",")[0]?.trim() || "Unknown";
      fileTypeCounts[type] = (fileTypeCounts[type] ?? 0) + 1;

      const day = new Date(s.created_at).toLocaleDateString(undefined, { month: "short", day: "numeric" });
      dailyCounts[day] = (dailyCounts[day] ?? 0) + 1;
    }

    return { familyCounts, dailyCounts, fileTypeCounts, total: items.length };
  }, [data]);

  if (isLoading) return <div className="p-10 text-center text-sm text-haze">Loading analytics…</div>;
  if (error) return <div className="rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">{error}</div>;

  if (total === 0) {
    return (
      <Card>
        <CardContent className="py-14 text-center text-sm text-haze">
          No completed scans yet — analytics will populate once you&rsquo;ve run a few.
        </CardContent>
      </Card>
    );
  }

  const familyEntries = Object.entries(familyCounts).sort((a, b) => b[1] - a[1]);
  const dayEntries = Object.entries(dailyCounts);
  const typeEntries = Object.entries(fileTypeCounts).sort((a, b) => b[1] - a[1]).slice(0, 8);

  return (
    <div className="space-y-4">
      <p className="text-xs text-haze">Computed from your last {total} completed scan(s).</p>

      <Card>
        <CardHeader><CardTitle>Predicted family distribution</CardTitle></CardHeader>
        <CardContent className="h-[280px]">
          <Bar
            data={{
              labels: familyEntries.map(([k]) => k),
              datasets: [
                {
                  label: "Scans",
                  data: familyEntries.map(([, v]) => v),
                  backgroundColor: familyEntries.map((_, i) => CHART_PALETTE[i % CHART_PALETTE.length]),
                  borderRadius: 6,
                },
              ],
            }}
            options={{
              maintainAspectRatio: false,
              plugins: { legend: { display: false } },
              scales: {
                x: { ticks: { color: AXIS_COLOR, font: { size: 10 } }, grid: { display: false } },
                y: { ticks: { color: AXIS_COLOR, stepSize: 1 }, grid: { color: GRID_COLOR } },
              },
            }}
          />
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Scans over time</CardTitle></CardHeader>
          <CardContent className="h-[260px]">
            <Line
              data={{
                labels: dayEntries.map(([k]) => k),
                datasets: [
                  {
                    label: "Scans",
                    data: dayEntries.map(([, v]) => v),
                    borderColor: "#3E7BFA",
                    backgroundColor: "rgba(62,123,250,0.15)",
                    fill: true,
                    tension: 0.35,
                    pointRadius: 3,
                    pointBackgroundColor: "#3E7BFA",
                  },
                ],
              }}
              options={{
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                  x: { ticks: { color: AXIS_COLOR, font: { size: 10 } }, grid: { display: false } },
                  y: { ticks: { color: AXIS_COLOR, stepSize: 1 }, grid: { color: GRID_COLOR } },
                },
              }}
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>File types submitted</CardTitle></CardHeader>
          <CardContent className="h-[260px]">
            <Bar
              data={{
                labels: typeEntries.map(([k]) => (k.length > 22 ? k.slice(0, 22) + "…" : k)),
                datasets: [
                  {
                    label: "Files",
                    data: typeEntries.map(([, v]) => v),
                    backgroundColor: "#9B5CFF",
                    borderRadius: 6,
                  },
                ],
              }}
              options={{
                indexAxis: "y" as const,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                  x: { ticks: { color: AXIS_COLOR, stepSize: 1 }, grid: { color: GRID_COLOR } },
                  y: { ticks: { color: AXIS_COLOR, font: { size: 10 } }, grid: { display: false } },
                },
              }}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
