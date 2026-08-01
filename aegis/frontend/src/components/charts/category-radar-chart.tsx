"use client";

import "./chart-setup";
import { Radar } from "react-chartjs-2";
import type { SuspiciousApiHit } from "@/lib/types";

interface CategoryRadarChartProps {
  suspiciousApis: SuspiciousApiHit[];
}

const CATEGORY_LABELS: Record<string, string> = {
  process_manipulation: "Process Injection",
  persistence: "Persistence",
  anti_debug: "Anti-Debug",
  anti_sandbox: "Anti-Sandbox",
  network: "Network / C2",
  input_capture: "Input Capture",
  crypto: "Crypto",
  execution: "Execution",
  dropper: "Dropper",
  discovery: "Discovery",
};

export function CategoryRadarChart({ suspiciousApis }: CategoryRadarChartProps) {
  const counts: Record<string, number> = {};
  for (const key of Object.keys(CATEGORY_LABELS)) counts[key] = 0;
  for (const hit of suspiciousApis) {
    if (counts[hit.category] !== undefined) counts[hit.category] += 1;
  }

  const hasAnySignal = Object.values(counts).some((v) => v > 0);
  if (!hasAnySignal) {
    return (
      <div className="flex h-full min-h-[220px] items-center justify-center text-center text-sm text-haze">
        No suspicious API categories were matched in this sample&rsquo;s imports.
      </div>
    );
  }

  const labels = Object.keys(counts).map((k) => CATEGORY_LABELS[k]);
  const values = Object.values(counts);
  const max = Math.max(4, ...values);

  const data = {
    labels,
    datasets: [
      {
        label: "API hits",
        data: values,
        backgroundColor: "rgba(155,92,255,0.18)",
        borderColor: "#9B5CFF",
        borderWidth: 2,
        pointBackgroundColor: "#3E7BFA",
        pointBorderColor: "#0F1526",
        pointRadius: 3,
      },
    ],
  };

  return (
    <Radar
      data={data}
      options={{
        maintainAspectRatio: false,
        scales: {
          r: {
            angleLines: { color: "rgba(139,178,255,0.1)" },
            grid: { color: "rgba(139,178,255,0.1)" },
            pointLabels: { color: "#8B93AD", font: { size: 10 } },
            ticks: { display: false, stepSize: 1 },
            suggestedMin: 0,
            suggestedMax: max,
          },
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: "#141C33",
            borderColor: "rgba(139,178,255,0.2)",
            borderWidth: 1,
            titleColor: "#E7ECFB",
            bodyColor: "#E7ECFB",
          },
        },
      }}
    />
  );
}
