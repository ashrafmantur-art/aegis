import { ShieldMark } from "./shield-mark";
import { cn } from "@/lib/utils";

// Single source of truth for the product name. Every page that used to
// hardcode the old brand's markup now renders <Logo /> instead -- change
// the brand once here and it's correct everywhere (nav, sidebar, auth
// pages, footer).
export const BRAND_NAME = "AI BASED MALWARE DETECTION";
export const BRAND_TAGLINE = "AI-Powered Malware Detection & Threat Intelligence Platform";

interface LogoProps {
  /** "full" = single-line wordmark (landing nav, auth cards). "stacked" = two lines, for narrow rails like the sidebar. */
  variant?: "full" | "stacked";
  size?: "sm" | "md" | "lg";
  iconOnly?: boolean;
  className?: string;
}

const ICON_SIZES: Record<NonNullable<LogoProps["size"]>, string> = {
  sm: "h-5 w-5",
  md: "h-6 w-6",
  lg: "h-8 w-8",
};

const WORDMARK_SIZES: Record<NonNullable<LogoProps["size"]>, string> = {
  sm: "text-[10px] tracking-[0.1em]",
  md: "text-[13px] tracking-[0.09em] sm:text-sm",
  lg: "text-2xl tracking-[0.04em] sm:text-3xl",
};

export function Logo({ variant = "full", size = "md", iconOnly = false, className }: LogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <ShieldMark className={cn(ICON_SIZES[size], "shrink-0")} />
      {!iconOnly && (
        <span
          className={cn(
            "font-display font-bold leading-[1.15] text-mist",
            WORDMARK_SIZES[size],
          )}
        >
          {variant === "stacked" ? (
            <>
              <span className="block">
                <span className="text-signal-bright">AI</span> BASED
              </span>
              <span className="block">MALWARE DETECTION</span>
            </>
          ) : (
            <>
              <span className="text-signal-bright">AI</span> BASED MALWARE DETECTION
            </>
          )}
        </span>
      )}
    </span>
  );
}
