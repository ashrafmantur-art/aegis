"use client";

import "./chart-setup";
import { Doughnut } from "react-chartjs-2";
import { CHART_PALETTE } from "./chart-setup";
import { familyLabel } from "@/lib/utils";

interface FamilyPieChartProps {
  classProbabilities: Record<string, number> | null;
  /** Fallback when no trained model ran (heuristic mode has no distribution) */
  fallbackFamily?: string | null;
}

export function FamilyPieChart({ classProbabilities, fallbackFamily }: FamilyPieChartProps) {
  if (!classProbabilities) {
    return (
      <div className="flex h-full min-h-[220px] flex-col items-center justify-center text-center text-sm text-haze">
        <p>No class-probability distribution is available.</p>
        <p className="mt-1 text-xs">
          This scan was classified by the heuristic fallback (no trained model loaded), which
          returns a single family guess rather than a full distribution
          {fallbackFamily ? ` — it flagged this as ${familyLabel(fallbackFamily)}.` : "."}
        </p>
      </div>
    );
  }

  const entries = Object.entries(classProbabilities)
    .filter(([, v]) => v > 0.001)
    .sort((a, b) => b[1] - a[1]);

  const data = {
    labels: entries.map(([k]) => familyLabel(k)),
    datasets: [
      {
        data: entries.map(([, v]) => Math.round(v * 1000) / 10),
        backgroundColor: entries.map((_, i) => CHART_PALETTE[i % CHART_PALETTE.length]),
        borderColor: "#0F1526",
        borderWidth: 2,
        hoverOffset: 6,
      },
    ],
  };

  return (
    <Doughnut
      data={data}
      options={{
        maintainAspectRatio: false,
        cutout: "62%",
        plugins: {
          legend: {
            position: "right",
            labels: { color: "#8B93AD", boxWidth: 10, boxHeight: 10, font: { size: 11 }, padding: 10 },
          },
          tooltip: {
            backgroundColor: "#141C33",
            borderColor: "rgba(139,178,255,0.2)",
            borderWidth: 1,
            titleColor: "#E7ECFB",
            bodyColor: "#E7ECFB",
            callbacks: { label: (ctx) => `${ctx.label}: ${ctx.parsed}%` },
          },
        },
      }}
    />
  );
}
