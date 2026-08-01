"use client";

import { motion } from "framer-motion";
import { X } from "lucide-react";
import { RiskGauge } from "@/components/charts/risk-gauge";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/utils";

interface ScanningAnimationProps {
  fileName: string;
  fileSize: number;
  uploadProgress: number; // 0-100, real bytes-sent progress from XHR
  phase: "uploading" | "analyzing";
  /** Only meaningful during "uploading" -- once the file has reached the
   *  server (phase flips to "analyzing"), there's nothing left client-side
   *  to cancel, so the button is omitted for that phase entirely. */
  onCancel?: () => void;
}

/**
 * Two honestly-distinct phases:
 *  - "uploading": a real progress bar driven by XHR upload progress events.
 *  - "analyzing": the upload is done and we're waiting on the server's
 *    static-analysis + classification pipeline, whose duration we don't
 *    know in advance -- shown as an indeterminate sweeping gauge rather
 *    than a fabricated percentage.
 */
export function ScanningAnimation({ fileName, fileSize, uploadProgress, phase, onCancel }: ScanningAnimationProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass-panel flex flex-col items-center rounded-2xl p-10 text-center"
    >
      <RiskGauge confidence={0} riskLevel="medium" scanning size={200} />

      <p className="mt-6 max-w-full truncate font-display text-base font-semibold text-mist">
        {fileName}
      </p>
      <p className="text-xs text-haze">{formatBytes(fileSize)}</p>

      <div className="mt-6 w-full max-w-sm">
        {phase === "uploading" ? (
          <>
            <div className="mb-2 flex justify-between text-xs text-haze">
              <span>Uploading…</span>
              <span className="mono-tabular">{uploadProgress}%</span>
            </div>
            <Progress value={uploadProgress} />
            {onCancel && (
              <button
                type="button"
                onClick={onCancel}
                className="mx-auto mt-4 flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs font-medium text-haze transition-colors hover:border-alarm/40 hover:text-alarm"
              >
                <X className="h-3.5 w-3.5" /> Cancel upload
              </button>
            )}
          </>
        ) : (
          <>
            <div className="mb-2 flex justify-between text-xs text-haze">
              <span>Running static analysis & classification…</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full border border-line bg-abyss-2">
              <div className="h-full w-1/3 animate-shimmer rounded-full bg-gradient-to-r from-transparent via-signal to-transparent bg-[length:200%_100%]" />
            </div>
          </>
        )}
      </div>

      <ul className="mt-6 space-y-1.5 text-left text-xs text-haze">
        <li>✓ Hashing (MD5 / SHA1 / SHA256)</li>
        <li className={phase === "analyzing" ? "text-mist" : ""}>
          {phase === "analyzing" ? "→" : "·"} PE structure, entropy & string extraction
        </li>
        <li className={phase === "analyzing" ? "text-mist" : ""}>
          {phase === "analyzing" ? "→" : "·"} YARA rule matching
        </li>
        <li className={phase === "analyzing" ? "text-mist" : ""}>
          {phase === "analyzing" ? "→" : "·"} ML classification & risk scoring
        </li>
      </ul>
    </motion.div>
  );
}
