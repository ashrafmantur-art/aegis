"use client";

import { Suspense, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { motion } from "framer-motion";
import { CheckCircle2, KeyRound } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { ParticleField } from "@/components/background/particle-field";
import { Logo } from "@/components/brand/logo";
import { authApi } from "@/lib/api";
import { ApiError } from "@/lib/auth-context";

function RequestResetForm({ onIssued }: { onIssued: (token: string | null) => void }) {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      const res = await authApi.forgotPassword(email);
      setMessage(res.detail);
      // In dev (no email transport wired up yet -- Phase 4), the backend
      // hands back the token directly so this flow stays real end-to-end
      // instead of dead-ending on "check your email" with nothing to check.
      onIssued(res.reset_token);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong. Try again.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="mt-6 space-y-4">
      <div>
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />
      </div>
      {message && !error && (
        <p className="flex items-start gap-2 rounded-xl border border-spectre/30 bg-spectre/10 px-3 py-2 text-sm text-spectre">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          {message}
        </p>
      )}
      {error && (
        <p className="rounded-xl border border-alarm/30 bg-alarm/10 px-3 py-2 text-sm text-alarm">{error}</p>
      )}
      <Button type="submit" className="w-full" isLoading={isLoading}>
        Send reset link
      </Button>
    </form>
  );
}

function ResetForm({ token, viaDevMode }: { token: string; viaDevMode: boolean }) {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      await authApi.resetPassword(token, password);
      setSuccess(true);
      setTimeout(() => router.push("/login"), 1800);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That reset link is invalid or expired.");
    } finally {
      setIsLoading(false);
    }
  }

  if (success) {
    return (
      <div className="mt-6 flex flex-col items-center gap-2 py-4 text-center">
        <CheckCircle2 className="h-8 w-8 text-spectre" />
        <p className="text-sm text-mist">Password updated. Redirecting to sign in…</p>
      </div>
    );
  }

  return (
    <>
      {viaDevMode && (
        <div className="mt-4 rounded-xl border border-caution/30 bg-caution/10 px-3 py-2.5 text-xs text-caution">
          <p className="font-semibold">Development mode</p>
          <p className="mt-1 text-caution/90">
            Email delivery isn&rsquo;t wired up yet (Phase 4 adds it). The backend returned this
            reset token directly so the flow still works end-to-end today.
          </p>
        </div>
      )}
      <form onSubmit={handleSubmit} className="mt-4 space-y-4">
        <div>
          <Label htmlFor="new_password">New password</Label>
          <Input
            id="new_password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
          />
        </div>
        {error && (
          <p className="rounded-xl border border-alarm/30 bg-alarm/10 px-3 py-2 text-sm text-alarm">{error}</p>
        )}
        <Button type="submit" className="w-full" isLoading={isLoading}>
          Reset password
        </Button>
      </form>
    </>
  );
}

function ForgotPasswordContent() {
  const searchParams = useSearchParams();
  const tokenFromUrl = searchParams.get("token");
  const [devToken, setDevToken] = useState<string | null>(null);
  const activeToken = tokenFromUrl ?? devToken;

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-void px-4">
      <ParticleField className="absolute inset-0" />
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass-panel relative z-10 w-full max-w-sm rounded-2xl p-8"
      >
        <Link href="/" className="mb-6 flex items-center justify-center text-center">
          <Logo size="md" />
        </Link>

        {activeToken ? (
          <>
            <h1 className="flex items-center justify-center gap-2 text-center font-display text-xl font-semibold text-mist">
              <KeyRound className="h-5 w-5 text-signal-bright" /> Set a new password
            </h1>
            <p className="mt-1 text-center text-sm text-haze">This link is valid for 30 minutes.</p>
            <ResetForm token={activeToken} viaDevMode={!tokenFromUrl} />
          </>
        ) : (
          <>
            <h1 className="text-center font-display text-xl font-semibold text-mist">Reset your password</h1>
            <p className="mt-1 text-center text-sm text-haze">
              We&rsquo;ll generate a reset link for the account tied to your email.
            </p>
            <RequestResetForm onIssued={setDevToken} />
          </>
        )}

        <p className="mt-6 text-center text-sm text-haze">
          <Link href="/login" className="font-medium text-signal-bright hover:underline">
            Back to sign in
          </Link>
        </p>
      </motion.div>
    </div>
  );
}

export default function ForgotPasswordPage() {
  return (
    <Suspense fallback={null}>
      <ForgotPasswordContent />
    </Suspense>
  );
}
