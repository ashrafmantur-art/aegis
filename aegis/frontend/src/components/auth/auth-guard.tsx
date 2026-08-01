"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Shield } from "lucide-react";

export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !user) router.replace("/login");
  }, [isLoading, user, router]);

  if (isLoading || !user) {
    return (
      <div className="flex h-screen w-full items-center justify-center bg-void">
        <div className="flex flex-col items-center gap-3">
          <Shield className="h-9 w-9 animate-pulse-glow text-signal" />
          <p className="text-sm text-haze">Verifying session…</p>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
