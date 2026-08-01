"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  Download, Copy, Check, ArrowLeft, FileWarning,
  Globe, Network, KeyRound, AlertTriangle, Sparkles,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { RiskBadge, Badge } from "@/components/ui/badge";
import { RiskGauge } from "@/components/charts/risk-gauge";
import { FamilyPieChart } from "@/components/charts/family-pie-chart";
import { CategoryRadarChart } from "@/components/charts/category-radar-chart";
import { ThreatTimeline } from "@/components/charts/threat-timeline";
import { scanApi, ApiError } from "@/lib/api";
import { exportScanReportPdf } from "@/lib/pdf-export";
import type { ScanDetail } from "@/lib/types";
import { familyLabel, formatBytes, formatDate, formatPercent, riskMeta } from "@/lib/utils";

function CopyableHash({ label, value }: { label: string; value: string | null }) {
  const [copied, setCopied] = useState(false);
  if (!value) return null;
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg bg-abyss-2/50 px-3 py-2">
      <div className="min-w-0">
        <p className="text-[10px] uppercase tracking-wide text-haze">{label}</p>
        <p className="mono-tabular truncate text-xs text-mist">{value}</p>
      </div>
      <button
        onClick={() => {
          navigator.clipboard.writeText(value);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
        className="shrink-0 text-haze hover:text-mist"
        aria-label={`Copy ${label}`}
      >
        {copied ? <Check className="h-3.5 w-3.5 text-spectre" /> : <Copy className="h-3.5 w-3.5" />}
      </button>
    </div>
  );
}

export default function ResultPage() {
  const params = useParams<{ id: string }>();
  const [scan, setScan] = useState<ScanDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    scanApi
      .pollUntilDone(params.id, (update) => {
        if (!cancelled) setScan(update);
      })
      .catch((err) => !cancelled && setError(err instanceof ApiError ? err.message : "Failed to load scan."))
      .finally(() => !cancelled && setIsLoading(false));
    return () => {
      cancelled = true;
    };
  }, [params.id]);

  if (isLoading && !scan) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-haze">Loading report…</div>
    );
  }

  if (scan && (scan.status === "pending" || scan.status === "processing")) {
    return (
      <div className="mx-auto max-w-lg">
        <div className="glass-panel flex flex-col items-center rounded-2xl p-10 text-center">
          <RiskGauge confidence={0} riskLevel="medium" scanning size={200} />
          <p className="mt-6 max-w-full truncate font-display text-base font-semibold text-mist">
            {scan.file_name}
          </p>
          <p className="mt-2 text-sm text-haze">
            Running static analysis & classification in the background — this page updates
            automatically, no need to refresh.
          </p>
        </div>
      </div>
    );
  }

  if (error || !scan) {
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-14 text-center">
          <FileWarning className="h-9 w-9 text-alarm" />
          <p className="text-sm text-haze">{error ?? "Scan not found."}</p>
          <Link href="/dashboard/history">
            <Button variant="secondary" size="sm">Back to history</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  if (scan.status === "failed") {
    return (
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-14 text-center">
          <AlertTriangle className="h-9 w-9 text-alarm" />
          <p className="font-display text-base font-semibold text-mist">Analysis failed</p>
          <p className="max-w-md text-sm text-haze">
            {(scan.static_analysis as unknown as { error?: string })?.error ??
              "The file was stored but the analysis pipeline raised an error."}
          </p>
          <Link href="/dashboard/upload">
            <Button size="sm" className="mt-2">Try another file</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const meta = riskMeta(scan.risk_level);
  const pe = scan.static_analysis?.pe;
  const strings = scan.static_analysis?.strings;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link href="/dashboard/history" className="flex items-center gap-1.5 text-sm text-haze hover:text-mist">
          <ArrowLeft className="h-4 w-4" /> Back to history
        </Link>
        <Button onClick={() => exportScanReportPdf(scan)} variant="secondary" size="sm">
          <Download className="h-4 w-4" /> Download PDF
        </Button>
      </div>

      {/* --- Verdict header --- */}
      <Card className={meta.glow}>
        <CardContent className="flex flex-col items-center gap-6 md:flex-row md:items-start">
          <RiskGauge confidence={scan.confidence_score ?? 0} riskLevel={scan.risk_level} size={180} />
          <div className="flex-1 text-center md:text-left">
            <p className="truncate font-display text-lg font-bold text-mist">{scan.file_name}</p>
            <div className="mt-2 flex flex-wrap items-center justify-center gap-2 md:justify-start">
              <RiskBadge level={scan.risk_level} />
              <Badge>{familyLabel(scan.predicted_family)}</Badge>
              <Badge>{scan.prediction_method === "ml_model" ? "ML model" : "Heuristic"}</Badge>
              <Badge>{scan.file_type ?? "Unknown type"}</Badge>
            </div>
            <p className="mt-4 text-sm leading-relaxed text-haze">{scan.recommended_action}</p>
            <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3">
              <CopyableHash label="MD5" value={scan.md5} />
              <CopyableHash label="SHA1" value={scan.sha1} />
              <CopyableHash label="SHA256" value={scan.sha256} />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* --- Quick facts --- */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          ["File size", formatBytes(scan.file_size_bytes)],
          ["Entropy", scan.entropy !== null ? `${scan.entropy} / 8.0` : "—"],
          ["Confidence", formatPercent(scan.confidence_score)],
          ["Scanned", formatDate(scan.created_at)],
        ].map(([label, value]) => (
          <Card key={label}>
            <CardContent className="py-4">
              <p className="mono-tabular text-lg font-semibold text-mist">{value}</p>
              <p className="text-xs text-haze">{label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* --- AI Explanation --- */}
      {scan.ai_explanation && (
        <Card className="border-ultraviolet/20 bg-gradient-to-br from-ultraviolet/[0.07] to-transparent">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-ultraviolet-bright" />
              AI Explanation
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-relaxed text-mist">{scan.ai_explanation}</p>
            <p className="mt-3 text-[11px] text-haze">
              Generated directly from this report&rsquo;s own static analysis, YARA, and classification
              output — every statement here also appears, in full detail, in the sections below.
            </p>
          </CardContent>
        </Card>
      )}

      {/* --- Charts --- */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Family probability distribution</CardTitle></CardHeader>
          <CardContent className="h-[260px]">
            <FamilyPieChart classProbabilities={scan.class_probabilities} fallbackFamily={scan.predicted_family} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Suspicious API categories</CardTitle></CardHeader>
          <CardContent className="h-[260px]">
            <CategoryRadarChart suspiciousApis={scan.suspicious_apis} />
          </CardContent>
        </Card>
      </div>

      {/* --- Timeline + MITRE --- */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Analysis timeline</CardTitle></CardHeader>
          <CardContent><ThreatTimeline scan={scan} /></CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>MITRE ATT&CK mapping</CardTitle></CardHeader>
          <CardContent>
            {scan.mitre_attack.length === 0 ? (
              <p className="text-sm text-haze">No techniques mapped for this sample.</p>
            ) : (
              <div className="space-y-2">
                {scan.mitre_attack.map((t) => (
                  <div key={t.id} className="flex items-center gap-3 rounded-lg bg-abyss-2/50 px-3 py-2">
                    <span className="mono-tabular rounded bg-ultraviolet/15 px-2 py-0.5 text-xs font-semibold text-ultraviolet-bright">
                      {t.id}
                    </span>
                    <span className="text-sm text-mist">{t.name}</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* --- YARA matches --- */}
      <Card>
        <CardHeader>
          <CardTitle>Matched YARA rules ({scan.yara_matches.length})</CardTitle>
        </CardHeader>
        <CardContent>
          {scan.yara_matches.length === 0 ? (
            <p className="text-sm text-haze">No YARA rules matched this sample.</p>
          ) : (
            <div className="space-y-2">
              {scan.yara_matches.map((m) => (
                <div key={m.rule} className="rounded-lg border border-line bg-abyss-2/40 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-sm text-mist">{m.rule}</span>
                    <RiskBadge level={m.meta.severity} size="sm" />
                  </div>
                  <p className="mt-1 text-xs text-haze">{m.meta.description}</p>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* --- Suspicious APIs --- */}
      {scan.suspicious_apis.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Suspicious API imports ({scan.suspicious_apis.length})</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="text-xs text-haze">
                  <th className="pb-2 pr-4 font-medium">API</th>
                  <th className="pb-2 pr-4 font-medium">Category</th>
                  <th className="pb-2 font-medium">MITRE</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {scan.suspicious_apis.map((api, i) => (
                  <tr key={`${api.api}-${i}`}>
                    <td className="py-2 pr-4 font-mono text-xs text-mist">{api.api}</td>
                    <td className="py-2 pr-4 text-xs capitalize text-haze">{api.category.replace(/_/g, " ")}</td>
                    <td className="py-2 font-mono text-xs text-ultraviolet-bright">{api.mitre}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* --- PE structure --- */}
      {pe && (
        <Card>
          <CardHeader><CardTitle>PE structure</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Machine", pe.machine],
                ["Subsystem", pe.subsystem],
                ["Entry point", pe.entry_point],
                ["Compiler", pe.compiler_info?.compiler_guess],
                ["Compiled", pe.compile_timestamp ?? "unknown"],
                ["Sections", String(pe.sections?.length ?? 0)],
                ["Imported DLLs", String(pe.imported_dlls?.length ?? 0)],
                ["Signed", pe.digital_signature?.is_signed ? "Yes" : "No"],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg bg-abyss-2/50 px-3 py-2">
                  <p className="text-[10px] uppercase tracking-wide text-haze">{label}</p>
                  <p className="mono-tabular truncate text-xs text-mist">{value}</p>
                </div>
              ))}
            </div>

            {pe.sections && pe.sections.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="text-xs text-haze">
                      <th className="pb-2 pr-4 font-medium">Section</th>
                      <th className="pb-2 pr-4 font-medium">Raw size</th>
                      <th className="pb-2 pr-4 font-medium">Entropy</th>
                      <th className="pb-2 font-medium">Flags</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {pe.sections.map((s) => (
                      <tr key={s.name}>
                        <td className="py-2 pr-4 font-mono text-xs text-mist">{s.name}</td>
                        <td className="py-2 pr-4 mono-tabular text-xs text-haze">{formatBytes(s.raw_size)}</td>
                        <td
                          className={`py-2 pr-4 mono-tabular text-xs ${s.entropy >= 7.2 ? "text-alarm" : "text-haze"}`}
                        >
                          {s.entropy}
                        </td>
                        <td className="py-2 text-xs text-haze">
                          {s.executable && <span className="mr-1.5 text-caution">EXEC</span>}
                          {s.writable && <span className="text-alarm">WRITE</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {pe.digital_signature && (
              <div className="rounded-lg border border-line bg-abyss-2/40 p-3 text-xs text-haze">
                <p className="font-medium text-mist">Digital signature</p>
                <p className="mt-1">{pe.digital_signature.note}</p>
                {pe.digital_signature.signer && <p className="mt-1">Signer: {pe.digital_signature.signer}</p>}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* --- IOCs --- */}
      {strings && (strings.iocs.urls.length > 0 || strings.iocs.ips.length > 0 || strings.iocs.registry_keys.length > 0) && (
        <Card>
          <CardHeader><CardTitle>Indicators of compromise</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {strings.iocs.urls.length > 0 && (
              <div>
                <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-haze">
                  <Globe className="h-3.5 w-3.5" /> URLs / domains
                </p>
                <div className="space-y-1">
                  {strings.iocs.urls.map((u) => (
                    <p key={u} className="mono-tabular truncate rounded bg-abyss-2/50 px-2 py-1 text-xs text-mist">{u}</p>
                  ))}
                </div>
              </div>
            )}
            {strings.iocs.ips.length > 0 && (
              <div>
                <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-haze">
                  <Network className="h-3.5 w-3.5" /> IP addresses
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {strings.iocs.ips.map((ip) => (
                    <span key={ip} className="mono-tabular rounded bg-abyss-2/50 px-2 py-1 text-xs text-mist">{ip}</span>
                  ))}
                </div>
              </div>
            )}
            {strings.iocs.registry_keys.length > 0 && (
              <div>
                <p className="mb-2 flex items-center gap-1.5 text-xs font-medium text-haze">
                  <KeyRound className="h-3.5 w-3.5" /> Registry references
                </p>
                <div className="space-y-1">
                  {strings.iocs.registry_keys.map((k) => (
                    <p key={k} className="mono-tabular truncate rounded bg-abyss-2/50 px-2 py-1 text-xs text-mist">{k}</p>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
