"use client";

import { riskMeta } from "@/lib/utils";
import type { RiskLevel } from "@/lib/types";
import { cn } from "@/lib/utils";

interface RiskGaugeProps {
  /** 0..1 */
  confidence: number;
  riskLevel: RiskLevel | string | null;
  /** Shows an active radar sweep instead of a settled reading. */
  scanning?: boolean;
  size?: number;
  label?: string;
}

const SEGMENTS = 32;

/**
 * The core threat gauge: a ring of shield-plate segments that fill
 * clockwise to the confidence score, with a rotating radar sweep while a
 * scan is in flight. Reused on the dashboard,
 * the upload/scanning screen, and the results page so "reading a risk
 * score" always looks the same across the product.
 */
export function RiskGauge({ confidence, riskLevel, scanning = false, size = 220, label }: RiskGaugeProps) {
  const meta = riskMeta(riskLevel);
  const radius = size / 2 - 14;
  const center = size / 2;
  const filledSegments = scanning ? SEGMENTS : Math.round(SEGMENTS * Math.min(1, Math.max(0, confidence)));

  const segments = Array.from({ length: SEGMENTS }, (_, i) => {
    const angle = (i / SEGMENTS) * 360 - 90;
    const gapDeg = 3;
    const startAngle = angle + gapDeg / 2;
    const endAngle = angle + 360 / SEGMENTS - gapDeg / 2;
    const toRad = (deg: number) => (deg * Math.PI) / 180;
    const x1 = center + radius * Math.cos(toRad(startAngle));
    const y1 = center + radius * Math.sin(toRad(startAngle));
    const x2 = center + radius * Math.cos(toRad(endAngle));
    const y2 = center + radius * Math.sin(toRad(endAngle));
    const isActive = i < filledSegments;
    return (
      <path
        key={i}
        d={`M ${x1} ${y1} A ${radius} ${radius} 0 0 1 ${x2} ${y2}`}
        stroke={isActive ? meta.hex : "rgba(139,178,255,0.12)"}
        strokeWidth={scanning ? 5 : 7}
        fill="none"
        strokeLinecap="round"
        style={{
          transition: "stroke 0.4s ease, opacity 0.4s ease",
          opacity: scanning ? (isActive ? 0.35 : 0.2) : 1,
        }}
      />
    );
  });

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className={cn(scanning && "animate-[sweep-rotate_2.2s_linear_infinite]")}>
        {segments}
      </svg>
      {scanning && (
        <svg width={size} height={size} className="absolute inset-0 animate-sweep-rotate">
          <defs>
            <linearGradient id="sweepGradient" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor={meta.hex} stopOpacity="0" />
              <stop offset="100%" stopColor={meta.hex} stopOpacity="0.9" />
            </linearGradient>
          </defs>
          <line
            x1={center}
            y1={center}
            x2={center}
            y2={center - radius}
            stroke="url(#sweepGradient)"
            strokeWidth={3}
          />
        </svg>
      )}
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        {scanning ? (
          <>
            <span className="font-display text-lg font-semibold text-signal-bright animate-pulse-glow">
              SCANNING
            </span>
            <span className="text-xs text-haze mt-1">analyzing…</span>
          </>
        ) : (
          <>
            <span className={cn("font-display text-3xl font-bold", meta.color)}>
              {Math.round(confidence * 100)}%
            </span>
            <span className={cn("text-xs font-semibold uppercase tracking-wider mt-1", meta.color)}>
              {meta.label}
            </span>
            {label && <span className="text-[11px] text-haze mt-0.5">{label}</span>}
          </>
        )}
      </div>
    </div>
  );
}
