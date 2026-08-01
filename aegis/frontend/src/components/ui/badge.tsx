import { cn } from "@/lib/utils";
import { riskMeta } from "@/lib/utils";
import type { RiskLevel } from "@/lib/types";

export function Badge({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-line px-2.5 py-1 text-xs font-medium text-haze",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function RiskBadge({ level, size = "md" }: { level: RiskLevel | string | null | undefined; size?: "sm" | "md" }) {
  const meta = riskMeta(level);
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full font-semibold uppercase tracking-wide",
        meta.color,
        meta.bg,
        size === "sm" ? "px-2 py-0.5 text-[10px]" : "px-3 py-1 text-xs",
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full animate-pulse-glow", meta.color.replace("text-", "bg-"))} />
      {meta.label}
    </span>
  );
}
