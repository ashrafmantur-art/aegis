"use client";

import { forwardRef, type InputHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  error?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, error, ...props }, ref) => {
    return (
      <div className="w-full">
        <input
          ref={ref}
          className={cn(
            "w-full h-11 rounded-xl bg-abyss-2/70 border border-line px-3.5 text-sm text-mist",
            "placeholder:text-haze/70 outline-none transition-colors",
            "focus:border-signal/60 focus:bg-abyss-2",
            error && "border-alarm/60",
            className,
          )}
          {...props}
        />
        {error ? <p className="mt-1.5 text-xs text-alarm">{error}</p> : null}
      </div>
    );
  },
);
Input.displayName = "Input";

export function Label({ children, htmlFor }: { children: React.ReactNode; htmlFor?: string }) {
  return (
    <label htmlFor={htmlFor} className="mb-1.5 block text-xs font-medium text-haze uppercase tracking-wide">
      {children}
    </label>
  );
}
