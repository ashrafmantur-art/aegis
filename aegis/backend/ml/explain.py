"""
ml/explain.py
==============
Turns the structured output of a scan (feature extraction + YARA +
classification + risk scoring) into a short, human-readable paragraph --
the "AI Explanation" shown at the top of a scan report, in the style of
a SOC analyst's summary rather than a raw JSON dump. Matches the kind of
narrative a scanner's UI typically shows, e.g.:

    "This executable matches behavioural characteristics of the trojan
    family. Detected: high-entropy/packed sections, suspicious API
    imports (process manipulation, network), no valid digital signature.
    Confidence: 87% (via trained ML classifier).
    Recommended action: Quarantine immediately..."

This is deliberately template-based, not a call out to an LLM: every
sentence is assembled directly from fields the rest of the pipeline
already computed and that appear elsewhere in the same report, so the
explanation can never claim something the structured data doesn't
support. That mirrors the "heuristic vs ml_model, always say which"
honesty ml/predict.py already uses -- an explanation that invents
specifics (a fabricated AV-style variant name like "Win32.Agent", an
invented C2 domain) would be worse than no explanation at all on a
security tool, so this module only ever describes signals that are
independently visible in static_analysis on the same report.
"""

from __future__ import annotations

from typing import Any

from ml.feature_extractor import StaticFeatures
from ml.predict import Prediction

_FAMILY_DESCRIPTIONS: dict[str, str] = {
    "benign": "does not exhibit the static characteristics this engine associates with malware",
    "trojan": "matches behavioural characteristics commonly associated with trojans (disguised software with unauthorized functionality)",
    "virus": "matches static characteristics commonly associated with self-replicating viruses",
    "worm": "matches patterns commonly associated with worms (network self-propagation without user action)",
    "spyware": "matches patterns commonly associated with spyware (covert data collection)",
    "rootkit": "matches patterns commonly associated with rootkits (concealment and privilege abuse)",
    "backdoor": "matches patterns commonly associated with backdoors (unauthorized persistent remote access)",
    "ransomware": "matches patterns commonly associated with ransomware (file encryption for extortion)",
    "downloader": "matches patterns commonly associated with downloaders (fetching further payloads at runtime)",
    "dropper": "matches patterns commonly associated with droppers (deploying an embedded secondary payload)",
    "loader": "matches patterns commonly associated with loaders (staging code for in-memory execution)",
    "botnet": "matches patterns commonly associated with botnet clients (command-and-control-driven remote control)",
    "keylogger": "matches patterns commonly associated with keyloggers (keystroke/input capture)",
    "adware": "matches patterns commonly associated with adware (unwanted advertising injection)",
    "cryptominer": "matches patterns commonly associated with cryptominers (unauthorized compute/resource hijacking)",
    "fileless_malware": "matches patterns commonly associated with fileless malware (script-based or in-memory-only execution, no standalone PE payload)",
}


def _evidence_bits(features: StaticFeatures, yara_matches: list[dict[str, Any]]) -> list[str]:
    """Concrete, traceable observations -- every clause here maps to a field elsewhere in the report."""
    bits: list[str] = []

    packing = features.packing_indicators or {}
    if packing.get("likely_packed"):
        bits.append("high-entropy / packed sections")

    categories = sorted({hit["category"].replace("_", " ") for hit in features.suspicious_apis})
    if categories:
        shown = categories[:4]
        more = f" and {len(categories) - 4} more" if len(categories) > 4 else ""
        bits.append(f"suspicious API imports ({', '.join(shown)}{more})")

    sig = (features.pe or {}).get("digital_signature", {}) if features.pe else {}
    if features.is_pe and not sig.get("is_signed"):
        bits.append("no valid digital signature")

    iocs = features.strings.get("iocs", {}) if features.strings else {}
    if iocs.get("ransom_note_keywords_found"):
        bits.append("ransom-note-style strings")
    if iocs.get("urls"):
        bits.append(f"{len(iocs['urls'])} embedded URL(s)")
    if iocs.get("ips"):
        bits.append(f"{len(iocs['ips'])} embedded IP address(es)")

    script = features.script_indicators or {}
    if script.get("likely_fileless"):
        n = len(script.get("indicators", []))
        bits.append(f"{n} fileless/script-execution indicator(s) (e.g. encoded/reflective code execution)")

    if yara_matches:
        rule_names = ", ".join(m["rule"] for m in yara_matches[:3])
        more = f" (+{len(yara_matches) - 3} more)" if len(yara_matches) > 3 else ""
        bits.append(f"{len(yara_matches)} YARA rule match(es): {rule_names}{more}")

    return bits


def _evidence_sentence(features: StaticFeatures, yara_matches: list[dict[str, Any]]) -> str:
    """Joins `_evidence_bits` into one readable clause, e.g.
    'Detected: high-entropy / packed sections, no valid digital signature,
    and 2 YARA rule match(es): packed_binary, process_injection_apis.'"""
    bits = _evidence_bits(features, yara_matches)
    if not bits:
        return "No specific suspicious static indicators were detected beyond the classification signal itself."
    if len(bits) == 1:
        return f"Detected: {bits[0]}."
    return f"Detected: {', '.join(bits[:-1])}, and {bits[-1]}."


def build_ai_explanation(
    features: StaticFeatures,
    prediction: Prediction,
    yara_matches: list[dict[str, Any]],
    risk: dict[str, Any],
) -> str:
    """
    Assembles the "AI Explanation" paragraph shown on the scan report.
    Pure function of already-computed analysis output (no I/O, nothing
    non-deterministic) -- safe and cheap to call for every scan,
    including benign ones (the wording adapts accordingly).
    """
    family = prediction.family
    description = _FAMILY_DESCRIPTIONS.get(family, f"was classified into the '{family}' family")
    file_kind = "This PE executable" if features.is_pe else "This file"
    verdict_sentence = f"{file_kind} {description}."

    evidence_sentence = _evidence_sentence(features, yara_matches)

    confidence_pct = round(prediction.confidence * 100, 1) if prediction.confidence is not None else None
    method_note = (
        "a trained ML classifier"
        if prediction.method == "ml_model"
        else (
            "heuristic rule-based scoring (this file has no PE structure for the "
            "PE-trained classifier to evaluate)"
            if features.is_pe is False
            else "heuristic rule-based scoring (no trained model artifact was loaded)"
        )
    )
    confidence_sentence = (
        f"Confidence: {confidence_pct}% (via {method_note})."
        if confidence_pct is not None
        else f"Assessed via {method_note}."
    )

    action_sentence = f"Recommended action: {risk['recommended_action']}"

    return " ".join([verdict_sentence, evidence_sentence, confidence_sentence, action_sentence])
