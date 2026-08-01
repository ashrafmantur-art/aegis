"use client";

import { CheckCircle2, XCircle, Loader2 } from "lucide-react";
import { cn, formatDate } from "@/lib/utils";
import type { ScanDetail } from "@/lib/types";

interface ThreatTimelineProps {
  scan: ScanDetail;
}

/**
 * Renders the actual pipeline stages backend/app/api/v1/scan.py runs, in
 * order, using only real fields from the scan record (created_at,
 * completed_at, status, counts). We deliberately do NOT invent
 * per-substep timestamps the backend doesn't record -- each stage shows
 * what ran and what it found, anchored to the two real timestamps we do
 * have.
 */
export function ThreatTimeline({ scan }: ThreatTimelineProps) {
  const failed = scan.status === "failed";
  const done = scan.status === "completed";

  const stages = [
    {
      title: "File received & stored",
      detail: `${scan.file_name} — hashes computed (MD5 / SHA1 / SHA256)`,
      done: true,
    },
    {
      title: "Static feature extraction",
      detail: scan.static_analysis?.pe
        ? "PE structure, sections, imports, and compiler info parsed"
        : "Entropy, strings, and file-type signature extracted (non-PE or unparsable PE)",
      done: true,
    },
    {
      title: "YARA rule matching",
      detail:
        scan.yara_matches.length > 0
          ? `${scan.yara_matches.length} rule(s) matched: ${scan.yara_matches.map((m) => m.rule).join(", ")}`
          : "No YARA rules matched",
      done: true,
    },
    {
      title: "Malware family classification",
      detail:
        scan.prediction_method === "ml_model"
          ? `Trained model (${scan.static_analysis?.model_name ?? "unknown"}) — predicted "${scan.predicted_family}"`
          : `Heuristic fallback (no trained model loaded) — flagged as "${scan.predicted_family}"`,
      done: true,
    },
    {
      title: "Risk scored & report generated",
      detail: `Risk level: ${scan.risk_level ?? "unknown"} · ${scan.mitre_attack.length} MITRE technique(s) mapped`,
      done,
    },
  ];

  return (
    <div className="space-y-0">
      {stages.map((stage, i) => (
        <div key={stage.title} className="flex gap-4">
          <div className="flex flex-col items-center">
            {failed && i === stages.length - 1 ? (
              <XCircle className="h-5 w-5 text-alarm" />
            ) : stage.done ? (
              <CheckCircle2 className="h-5 w-5 text-spectre" />
            ) : (
              <Loader2 className="h-5 w-5 animate-spin text-signal" />
            )}
            {i < stages.length - 1 && <div className="w-px flex-1 bg-line my-1" />}
          </div>
          <div className={cn("pb-6", i === stages.length - 1 && "pb-0")}>
            <p className="text-sm font-medium text-mist">{stage.title}</p>
            <p className="text-xs text-haze mt-0.5">{stage.detail}</p>
          </div>
        </div>
      ))}
      <div className="mt-2 flex items-center justify-between border-t border-line pt-3 text-xs text-haze">
        <span>Started {formatDate(scan.created_at)}</span>
        {failed ? (
          <span className="text-alarm">Analysis failed</span>
        ) : (
          <span>Status: {scan.status}</span>
        )}
      </div>
    </div>
  );
}
