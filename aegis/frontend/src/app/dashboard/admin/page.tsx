"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Doughnut } from "react-chartjs-2";
import "@/components/charts/chart-setup";
import { Users, ShieldAlert, Activity, Cpu, Trash2, Check, X, ArrowLeft } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { RiskBadge } from "@/components/ui/badge";
import { useAuth } from "@/lib/auth-context";
import { adminApi, ApiError } from "@/lib/api";
import type { AdminStats, AdminUser } from "@/lib/types";
import { formatDate } from "@/lib/utils";

function StatCard({
  icon: Icon,
  label,
  value,
  accent,
}: {
  icon: React.ElementType;
  label: string;
  value: string | number;
  accent: string;
}) {
  return (
    <Card>
      <CardContent className="flex items-center gap-4">
        <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${accent}`}>
          <Icon className="h-5 w-5" />
        </div>
        <div>
          <p className="font-display text-2xl font-bold text-mist">{value}</p>
          <p className="text-xs text-haze">{label}</p>
        </div>
      </CardContent>
    </Card>
  );
}

function UserRow({ user, onChange }: { user: AdminUser; onChange: () => void }) {
  const { user: me } = useAuth();
  const [busy, setBusy] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [rowError, setRowError] = useState<string | null>(null);
  const isSelf = me?.id === user.id;

  async function toggleActive() {
    setBusy(true);
    setRowError(null);
    try {
      await adminApi.updateUser(user.id, { is_active: !user.is_active });
      onChange();
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Update failed.");
    } finally {
      setBusy(false);
    }
  }

  async function toggleRole() {
    setBusy(true);
    setRowError(null);
    try {
      await adminApi.updateUser(user.id, { role: user.role === "admin" ? "user" : "admin" });
      onChange();
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Update failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete() {
    setBusy(true);
    setRowError(null);
    try {
      await adminApi.deleteUser(user.id);
      onChange();
    } catch (err) {
      setRowError(err instanceof ApiError ? err.message : "Delete failed.");
      setBusy(false);
      setConfirmingDelete(false);
    }
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium text-mist">
          {user.full_name || user.username} {isSelf && <span className="text-xs text-haze">(you)</span>}
        </p>
        <p className="truncate text-xs text-haze">
          {user.email} · {user.scan_count} scan{user.scan_count === 1 ? "" : "s"} · joined{" "}
          {formatDate(user.created_at)}
        </p>
        {rowError && <p className="mt-1 text-xs text-alarm">{rowError}</p>}
      </div>
      <div className="flex items-center gap-2">
        <button
          onClick={toggleRole}
          disabled={busy || isSelf}
          title={isSelf ? "You can't change your own role" : "Toggle role"}
          className="rounded-full border border-line bg-abyss-2/60 px-3 py-1 text-xs font-medium capitalize text-mist transition-colors hover:border-signal/50 disabled:opacity-40"
        >
          {user.role}
        </button>
        <button
          onClick={toggleActive}
          disabled={busy || isSelf}
          title={isSelf ? "You can't deactivate your own account" : "Toggle active status"}
          className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors disabled:opacity-40 ${
            user.is_active
              ? "border-spectre/30 bg-spectre/10 text-spectre"
              : "border-alarm/30 bg-alarm/10 text-alarm"
          }`}
        >
          {user.is_active ? "Active" : "Disabled"}
        </button>
        {confirmingDelete ? (
          <div className="flex items-center gap-1">
            <button
              onClick={handleDelete}
              disabled={busy}
              className="flex h-8 w-8 items-center justify-center rounded-lg bg-alarm/20 text-alarm hover:bg-alarm/30"
              aria-label="Confirm delete"
            >
              <Check className="h-4 w-4" />
            </button>
            <button
              onClick={() => setConfirmingDelete(false)}
              disabled={busy}
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-line text-haze hover:text-mist"
              aria-label="Cancel delete"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <button
            onClick={() => setConfirmingDelete(true)}
            disabled={busy || isSelf}
            title={isSelf ? "You can't delete your own account" : "Delete user"}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-haze transition-colors hover:bg-alarm/10 hover:text-alarm disabled:opacity-30"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  );
}

export default function AdminPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const PAGE_SIZE = 20;

  const load = useCallback(async () => {
    setError(null);
    try {
      const [statsRes, usersRes] = await Promise.all([
        adminApi.stats(),
        adminApi.listUsers(page, PAGE_SIZE),
      ]);
      setStats(statsRes);
      setUsers(usersRes.items);
      setTotal(usersRes.total);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load admin data.");
    } finally {
      setIsLoading(false);
    }
  }, [page]);

  useEffect(() => {
    load();
  }, [load]);

  const riskChartData = useMemo(() => {
    if (!stats) return null;
    const order = ["benign", "low", "medium", "high", "critical"];
    const colors: Record<string, string> = {
      benign: "#22E58C",
      low: "#6BF5B4",
      medium: "#FFB13C",
      high: "#FB7185",
      critical: "#FF4468",
    };
    const present = order.filter((k) => stats.scans_by_risk_level[k]);
    return {
      labels: present.map((k) => k[0].toUpperCase() + k.slice(1)),
      datasets: [
        {
          data: present.map((k) => stats.scans_by_risk_level[k]),
          backgroundColor: present.map((k) => colors[k]),
          borderColor: "#0F1526",
          borderWidth: 2,
        },
      ],
    };
  }, [stats]);

  // Non-admins never see this page's data even if they navigate here
  // directly -- the backend enforces this too (403 on every /admin/*
  // call), this is just so the UI fails politely instead of erroring.
  if (user && user.role !== "admin") {
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-14 text-center">
          <ShieldAlert className="h-9 w-9 text-alarm" />
          <p className="font-display text-base font-semibold text-mist">Admins only</p>
          <p className="max-w-sm text-sm text-haze">
            Your account ({user.role}) doesn&rsquo;t have access to the admin panel.
          </p>
          <Link href="/dashboard">
            <Button variant="secondary" size="sm" className="mt-2">
              <ArrowLeft className="h-4 w-4" /> Back to dashboard
            </Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  if (isLoading) return <div className="p-10 text-center text-sm text-haze">Loading admin panel…</div>;

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-alarm/30 bg-alarm/10 px-4 py-3 text-sm text-alarm">{error}</div>
      )}

      {stats && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard icon={Users} label="Total users" value={stats.total_users} accent="bg-signal/10 text-signal-bright" />
            <StatCard icon={ShieldAlert} label="Admins" value={stats.admin_users} accent="bg-ultraviolet/10 text-ultraviolet-bright" />
            <StatCard icon={Activity} label="Scans (24h)" value={stats.scans_last_24h} accent="bg-caution/10 text-caution" />
            <StatCard
              icon={Cpu}
              label="Classifier"
              value={stats.ml_model_loaded ? "ML model" : "Heuristic"}
              accent="bg-spectre/10 text-spectre"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-1">
              <CardHeader>
                <CardTitle>Risk levels, all scans</CardTitle>
              </CardHeader>
              <CardContent className="h-[220px]">
                {riskChartData ? (
                  <Doughnut
                    data={riskChartData}
                    options={{
                      maintainAspectRatio: false,
                      cutout: "64%",
                      plugins: {
                        legend: { position: "bottom", labels: { color: "#8B93AD", boxWidth: 10, font: { size: 10 } } },
                      },
                    }}
                  />
                ) : (
                  <p className="flex h-full items-center justify-center text-sm text-haze">No scans yet.</p>
                )}
              </CardContent>
            </Card>

            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle>System status</CardTitle>
              </CardHeader>
              <CardContent className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
                <div className="rounded-lg bg-abyss-2/50 px-3 py-2.5">
                  <p className="text-[10px] uppercase tracking-wide text-haze">Total scans</p>
                  <p className="mt-0.5 font-semibold text-mist">{stats.total_scans}</p>
                </div>
                <div className="rounded-lg bg-abyss-2/50 px-3 py-2.5">
                  <p className="text-[10px] uppercase tracking-wide text-haze">Active users</p>
                  <p className="mt-0.5 font-semibold text-mist">
                    {stats.active_users} / {stats.total_users}
                  </p>
                </div>
                <div className="rounded-lg bg-abyss-2/50 px-3 py-2.5">
                  <p className="text-[10px] uppercase tracking-wide text-haze">Rate limiting</p>
                  <p className={`mt-0.5 font-semibold ${stats.rate_limiting_enabled ? "text-spectre" : "text-caution"}`}>
                    {stats.rate_limiting_enabled ? "Enabled" : "Disabled"}
                  </p>
                </div>
                {Object.entries(stats.scans_by_status).map(([k, v]) => (
                  <div key={k} className="rounded-lg bg-abyss-2/50 px-3 py-2.5">
                    <p className="text-[10px] uppercase tracking-wide capitalize text-haze">{k}</p>
                    <p className="mt-0.5 font-semibold text-mist">{v}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Users ({total})</CardTitle>
        </CardHeader>
        <div className="divide-y divide-line">
          {users.map((u) => (
            <UserRow key={u.id} user={u} onChange={load} />
          ))}
        </div>
        {total > PAGE_SIZE && (
          <div className="flex items-center justify-between border-t border-line px-5 py-3 text-xs text-haze">
            <span>
              Page {page} of {Math.max(1, Math.ceil(total / PAGE_SIZE))}
            </span>
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Prev
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={page >= Math.ceil(total / PAGE_SIZE)}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
