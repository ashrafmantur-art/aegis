"use client";

import { useState, type FormEvent } from "react";
import { CheckCircle2, KeyRound } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth-context";
import { authApi, ApiError } from "@/lib/api";

export default function SettingsPage() {
  const { user } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(false);
    setIsLoading(true);
    try {
      await authApi.changePassword(currentPassword, newPassword);
      setSuccess(true);
      setCurrentPassword("");
      setNewPassword("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update password.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="max-w-xl space-y-4">
      <Card>
        <CardHeader><CardTitle>Account</CardTitle></CardHeader>
        <CardContent className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="text-xs text-haze">Username</p>
            <p className="mt-0.5 text-mist">{user?.username}</p>
          </div>
          <div>
            <p className="text-xs text-haze">Email</p>
            <p className="mt-0.5 text-mist">{user?.email}</p>
          </div>
          <div>
            <p className="text-xs text-haze">Role</p>
            <p className="mt-0.5 capitalize text-mist">{user?.role}</p>
          </div>
          <div>
            <p className="text-xs text-haze">Account status</p>
            <p className="mt-0.5 text-mist">{user?.is_active ? "Active" : "Disabled"}</p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="h-4 w-4" /> Change password
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <Label htmlFor="current_password">Current password</Label>
              <Input
                id="current_password"
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
              />
            </div>
            <div>
              <Label htmlFor="new_password">New password</Label>
              <Input
                id="new_password"
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="At least 8 characters"
              />
            </div>
            {success && (
              <p className="flex items-center gap-2 rounded-xl border border-spectre/30 bg-spectre/10 px-3 py-2 text-sm text-spectre">
                <CheckCircle2 className="h-4 w-4" /> Password updated.
              </p>
            )}
            {error && (
              <p className="rounded-xl border border-alarm/30 bg-alarm/10 px-3 py-2 text-sm text-alarm">{error}</p>
            )}
            <Button type="submit" isLoading={isLoading}>Update password</Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
