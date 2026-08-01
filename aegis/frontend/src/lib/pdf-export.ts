import { jsPDF } from "jspdf";
import type { ScanDetail } from "./types";
import { formatBytes, formatDate, formatPercent, familyLabel } from "./utils";

const MARGIN = 16;
const PAGE_WIDTH = 210;
const CONTENT_WIDTH = PAGE_WIDTH - MARGIN * 2;

/**
 * Builds a structured PDF report directly from a ScanDetail record --
 * every field written here comes straight off the API response, nothing
 * is synthesized. Uses jsPDF's text/vector API (not a DOM screenshot) so
 * the output stays crisp and selectable/searchable as text.
 */
export function exportScanReportPdf(scan: ScanDetail) {
  const doc = new jsPDF({ unit: "mm", format: "a4" });
  let y = MARGIN;

  const colors = {
    signal: [62, 123, 250] as [number, number, number],
    ultraviolet: [155, 92, 255] as [number, number, number],
    ink: [20, 28, 51] as [number, number, number],
    muted: [110, 118, 140] as [number, number, number],
    text: [20, 24, 38] as [number, number, number],
    alarm: [217, 49, 79] as [number, number, number],
  };

  function ensureSpace(needed: number) {
    if (y + needed > 287) {
      doc.addPage();
      y = MARGIN;
    }
  }

  function heading(text: string) {
    ensureSpace(14);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(12);
    doc.setTextColor(...colors.signal);
    doc.text(text.toUpperCase(), MARGIN, y);
    y += 2;
    doc.setDrawColor(...colors.signal);
    doc.setLineWidth(0.4);
    doc.line(MARGIN, y, MARGIN + CONTENT_WIDTH, y);
    y += 6;
    doc.setTextColor(...colors.text);
  }

  function row(label: string, value: string) {
    ensureSpace(6);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(9);
    doc.setTextColor(...colors.muted);
    doc.text(label, MARGIN, y);
    doc.setFont("courier", "normal");
    doc.setTextColor(...colors.text);
    const lines = doc.splitTextToSize(value || "—", CONTENT_WIDTH - 45);
    doc.text(lines, MARGIN + 45, y);
    y += 5 * lines.length + 1;
  }

  function paragraph(text: string) {
    ensureSpace(6);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(9.5);
    doc.setTextColor(...colors.text);
    const lines = doc.splitTextToSize(text, CONTENT_WIDTH);
    doc.text(lines, MARGIN, y);
    y += 5 * lines.length + 3;
  }

  // --- Header --------------------------------------------------------------
  doc.setFillColor(...colors.ink);
  doc.rect(0, 0, PAGE_WIDTH, 32, "F");
  doc.setFont("helvetica", "bold");
  doc.setFontSize(13);
  doc.setTextColor(255, 255, 255);
  doc.text("AI BASED MALWARE DETECTION", MARGIN, 13);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(10);
  doc.setTextColor(210, 220, 245);
  doc.text("Malware Analysis Report", MARGIN, 20);
  doc.setFontSize(8.5);
  doc.setTextColor(160, 172, 205);
  doc.text(`Generated ${new Date().toLocaleString()}`, MARGIN, 26.5);
  y = 42;

  // --- Verdict banner --------------------------------------------------------
  const riskColor =
    scan.risk_level === "critical" || scan.risk_level === "high"
      ? colors.alarm
      : scan.risk_level === "medium"
        ? ([245, 158, 11] as [number, number, number])
        : ([16, 185, 129] as [number, number, number]);
  doc.setFillColor(...riskColor, );
  doc.roundedRect(MARGIN, y, CONTENT_WIDTH, 18, 2, 2, "F");
  doc.setTextColor(255, 255, 255);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(12);
  doc.text(`RISK LEVEL: ${(scan.risk_level ?? "unknown").toUpperCase()}`, MARGIN + 4, y + 8);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.text(
    `Predicted family: ${familyLabel(scan.predicted_family)} · Confidence: ${formatPercent(scan.confidence_score)}`,
    MARGIN + 4,
    y + 14,
  );
  y += 26;
  doc.setTextColor(...colors.text);

  // --- File identity ---------------------------------------------------------
  heading("File Identity");
  row("File name", scan.file_name);
  row("File type", scan.file_type ?? "—");
  row("File size", formatBytes(scan.file_size_bytes));
  row("MD5", scan.md5 ?? "—");
  row("SHA1", scan.sha1 ?? "—");
  row("SHA256", scan.sha256 ?? "—");
  row("Entropy", scan.entropy !== null ? `${scan.entropy} / 8.0` : "—");
  row("Scanned at", formatDate(scan.created_at));
  y += 2;

  // --- Detection summary -------------------------------------------------------
  heading("Detection Summary");
  row("Prediction method", scan.prediction_method === "ml_model" ? "Trained ML model" : "Heuristic fallback");
  row("Predicted family", familyLabel(scan.predicted_family));
  row("Confidence", formatPercent(scan.confidence_score));
  row("Risk level", (scan.risk_level ?? "unknown").toUpperCase());
  y += 2;
  paragraph(`Recommended action: ${scan.recommended_action || "—"}`);

  // --- AI Explanation -------------------------------------------------------
  if (scan.ai_explanation) {
    heading("AI Explanation");
    paragraph(scan.ai_explanation);
  }

  // --- YARA matches ---------------------------------------------------------
  heading(`Matched YARA Rules (${scan.yara_matches.length})`);
  if (scan.yara_matches.length === 0) {
    paragraph("No YARA rules matched this sample.");
  } else {
    for (const m of scan.yara_matches) {
      row(m.rule, `${m.meta.severity ?? "—"} · ${m.meta.description ?? ""}`);
    }
  }

  // --- MITRE ATT&CK ---------------------------------------------------------
  heading(`MITRE ATT&CK Mapping (${scan.mitre_attack.length})`);
  if (scan.mitre_attack.length === 0) {
    paragraph("No MITRE ATT&CK techniques were mapped for this sample.");
  } else {
    for (const t of scan.mitre_attack) {
      row(t.id, t.name);
    }
  }

  // --- Suspicious APIs -------------------------------------------------------
  heading(`Suspicious APIs (${scan.suspicious_apis.length})`);
  if (scan.suspicious_apis.length === 0) {
    paragraph("No suspicious API imports were identified.");
  } else {
    for (const api of scan.suspicious_apis.slice(0, 25)) {
      row(api.api, `${api.category} · ${api.mitre}`);
    }
    if (scan.suspicious_apis.length > 25) {
      paragraph(`…and ${scan.suspicious_apis.length - 25} more (see the full report in-app).`);
    }
  }

  // --- PE structure (if applicable) ------------------------------------------
  if (scan.static_analysis?.pe) {
    const pe = scan.static_analysis.pe;
    heading("PE Structure");
    row("Machine", pe.machine);
    row("Subsystem", pe.subsystem);
    row("Entry point", pe.entry_point);
    row("Compiler", pe.compiler_info?.compiler_guess ?? "unknown");
    row("Compiled", pe.compile_timestamp ?? "unknown");
    row("Sections", String(pe.sections?.length ?? 0));
    row("Imported DLLs", String(pe.imported_dlls?.length ?? 0));
    row("Digitally signed", pe.digital_signature?.is_signed ? "Yes" : "No");
  }

  ensureSpace(10);
  doc.setFontSize(7.5);
  doc.setTextColor(...colors.muted);
  doc.text(
    "Static analysis only. This report reflects file structure and heuristic/ML indicators, not dynamic/behavioral execution.",
    MARGIN,
    290,
  );

  doc.save(`malware-detection-report-${scan.sha256?.slice(0, 12) ?? scan.id.slice(0, 8)}.pdf`);
}
