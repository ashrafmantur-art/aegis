"""
app/services/risk_engine.py
============================
Combines the three independent signals the scan pipeline produces --
ML/heuristic family prediction, YARA rule matches, and raw static
indicators (suspicious APIs, packing) -- into the single risk_level shown
on the report, plus an aggregated MITRE ATT&CK technique list and a
recommended action.

Kept separate from app/api/v1/scan.py so the "how do we decide severity"
policy lives in one reviewable place instead of being buried inline in
the route handler.
"""

from __future__ import annotations

from typing import Any

from ml.feature_extractor import StaticFeatures
from ml.labels import FAMILY_BASE_RISK, MITRE_ATTACK_MAP, RECOMMENDED_ACTIONS, risk_rank
from ml.predict import Prediction

_SEVERITY_TO_RISK = {"critical": "critical", "high": "high", "medium": "medium", "low": "low"}


def _bump(current: str, candidate: str) -> str:
    return candidate if risk_rank(candidate) > risk_rank(current) else current


def assess_risk(
    features: StaticFeatures, prediction: Prediction, yara_matches: list[dict[str, Any]]
) -> dict[str, Any]:
    risk_level = FAMILY_BASE_RISK.get(prediction.family, "medium")

    # A confident heuristic/model prediction of "benign" can still be
    # overridden by hard evidence (YARA hits, ransom-note strings) --
    # those are deterministic pattern matches, not probabilistic guesses.
    for match in yara_matches:
        severity = match.get("meta", {}).get("severity")
        if severity in _SEVERITY_TO_RISK:
            risk_level = _bump(risk_level, _SEVERITY_TO_RISK[severity])

    if features.strings.get("iocs", {}).get("ransom_note_keywords_found"):
        risk_level = _bump(risk_level, "critical")

    # Fileless/script indicators (ml/feature_extractor.py:detect_script_indicators)
    # are independent, deterministic pattern matches like YARA -- surfaced
    # here regardless of which prediction method won, same reasoning as
    # the ransom-note bump above.
    script = features.script_indicators or {}
    if script.get("likely_fileless"):
        risk_level = _bump(risk_level, "high")

    # Conversely, temper an aggressive non-benign call that came from the
    # low-confidence heuristic fallback (no trained model) -- don't let a
    # 15%-confidence guess show up as "critical" on its own.
    if (
        prediction.method == "heuristic"
        and prediction.confidence < 0.4
        and not yara_matches
        and not script.get("likely_fileless")
    ):
        risk_level = "low" if risk_level in ("high", "critical") else risk_level

    # MITRE ATT&CK: family-level techniques + anything cited directly by a
    # matched YARA rule + anything cited by a matched suspicious API + any
    # script/fileless pattern matched directly in the file content.
    techniques: dict[str, str] = {}
    for tech in MITRE_ATTACK_MAP.get(prediction.family, []):
        techniques[tech["id"]] = tech["name"]
    for match in yara_matches:
        tech_id = match.get("meta", {}).get("mitre_technique")
        if tech_id:
            techniques.setdefault(tech_id, match.get("rule", tech_id))
    for hit in features.suspicious_apis:
        tech_id = hit.get("mitre")
        if tech_id:
            techniques.setdefault(tech_id, hit.get("category", tech_id))
    for hit in script.get("indicators", []):
        tech_id = hit.get("mitre")
        if tech_id:
            techniques.setdefault(tech_id, hit.get("pattern", tech_id))

    mitre_mapping = [{"id": tid, "name": name} for tid, name in sorted(techniques.items())]

    return {
        "risk_level": risk_level,
        "recommended_action": RECOMMENDED_ACTIONS[risk_level],
        "mitre_attack": mitre_mapping,
    }
