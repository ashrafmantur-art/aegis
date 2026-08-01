import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { RiskLevel } from "./types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  const value = bytes / Math.pow(1024, i);
  return `${value.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return "—";
  const seconds = Math.floor((Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "just now";
  const mins = Math.floor(seconds / 60);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  return formatDate(iso);
}

// Central risk-level -> visual mapping. Every gauge, badge, and chart in
// the app pulls from this instead of re-deciding colors ad hoc.
export const RISK_META: Record<
  RiskLevel,
  { label: string; color: string; hex: string; glow: string; bg: string }
> = {
  benign: { label: "Benign", color: "text-emerald", hex: "#22E58C", glow: "shadow-[0_0_18px_rgba(34,229,140,0.35)]", bg: "bg-emerald/10" },
  low: { label: "Low", color: "text-emerald", hex: "#22E58C", glow: "shadow-[0_0_18px_rgba(34,229,140,0.3)]", bg: "bg-emerald/10" },
  medium: { label: "Medium", color: "text-caution", hex: "#FFB13C", glow: "shadow-[0_0_18px_rgba(255,177,60,0.3)]", bg: "bg-caution/10" },
  high: { label: "High", color: "text-alarm", hex: "#FF4468", glow: "shadow-[0_0_18px_rgba(255,68,104,0.3)]", bg: "bg-alarm/10" },
  critical: { label: "Critical", color: "text-alarm", hex: "#FF4468", glow: "shadow-[0_0_24px_rgba(255,68,104,0.5)]", bg: "bg-alarm/15" },
};

export function riskMeta(level: RiskLevel | string | null | undefined) {
  const key = (level ?? "medium") as RiskLevel;
  return RISK_META[key] ?? RISK_META.medium;
}

export function familyLabel(family: string | null | undefined): string {
  if (!family) return "Unclassified";
  // "fileless_malware" -> "Fileless Malware" -- only the multi-word family
  // introduced alongside worm/loader, but handled generally so any future
  // snake_case family (see ml/labels.py:MALWARE_FAMILIES) displays correctly
  // too, instead of a naive single-char capitalize leaving the underscore visible.
  return family
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function extractErrorMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in (body as Record<string, unknown>)) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0 && typeof detail[0]?.msg === "string") {
      return detail[0].msg;
    }
  }
  return fallback;
}
