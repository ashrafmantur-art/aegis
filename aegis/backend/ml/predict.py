"""
ml/predict.py
=============
Serving-time inference, imported directly by app/api/v1/scan.py.

Two modes, and the response always says which one produced the result:

  * "ml_model"  -- a trained Random Forest / XGBoost model (from
                   ml/training/train.py) is loaded and produces the
                   prediction + calibrated-ish confidence.
  * "heuristic" -- no trained model artifact exists yet (fresh clone,
                   before anyone has run training), so a transparent,
                   rule-based scorer is used instead. This keeps the API
                   fully functional out of the box, but the result is
                   explicitly labeled as a heuristic, not a real ML
                   prediction, so the frontend/report never overstates
                   confidence in an untrained system.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from ml.feature_extractor import StaticFeatures, vectorize
from ml.labels import MALWARE_FAMILIES
from ml.model_loader import get_model

logger = logging.getLogger("aegis.ml.predict")


@dataclass
class Prediction:
    family: str
    confidence: float
    method: str  # "ml_model" | "heuristic"
    model_name: str | None
    class_probabilities: dict[str, float] | None


def _heuristic_predict(features: StaticFeatures) -> Prediction:
    """
    A small, explainable scoring function used only when no trained model
    is available. It sums weighted signals from static analysis -- packing,
    suspicious API categories present, signature status -- into a rough
    malware-family guess. This is intentionally conservative: it is meant
    to keep the pipeline usable end-to-end, not to replace real training.
    """
    categories = {hit["category"] for hit in features.suspicious_apis}
    score = 0.0
    family = "benign"

    if features.packing_indicators.get("likely_packed"):
        score += 0.15

    signature = (features.pe or {}).get("digital_signature", {})
    if features.is_pe and not signature.get("is_signed"):
        score += 0.05

    # Fileless/script indicators are a completely separate signal path
    # from the PE-import categories below (see
    # ml/feature_extractor.py:detect_script_indicators) -- checked first
    # and, if present, takes priority over the PE-derived guess, since a
    # script carrier with several of these hits is a stronger and more
    # specific signal than any single suspicious-API category.
    script = features.script_indicators or {}
    if script.get("likely_fileless"):
        family = "fileless_malware"
        score += 0.25 + 0.07 * len(script.get("indicators", []))

    # Combined-category patterns checked before the single-category
    # priority list below, since a *combination* is more specific than
    # either category alone: network reach + self-copy APIs together is
    # the static signature of a worm (propagation), not just a botnet
    # client or a dropper individually.
    elif "network" in categories and "dropper" in categories:
        family = "worm"
        score += 0.08 * len([h for h in features.suspicious_apis if h["category"] in ("network", "dropper")])
    # A packed sample whose only real signal is process/memory manipulation
    # (VirtualAlloc/VirtualProtect-style APIs) without persistence, crypto,
    # or input-capture APIs alongside it looks like a minimal loader stub
    # (stage-and-execute) rather than a fuller-featured trojan.
    elif features.packing_indicators.get("likely_packed") and categories == {"process_manipulation"}:
        family = "loader"
        score += 0.1 * len([h for h in features.suspicious_apis if h["category"] == "process_manipulation"])
    else:
        # Highest-signal category wins the family guess; this is a coarse
        # mapping, not a learned decision boundary.
        category_to_family = {
            "input_capture": "keylogger",
            "crypto": "ransomware",
            "process_manipulation": "trojan",
            "persistence": "backdoor",
            "network": "botnet",
            "dropper": "dropper",
            "anti_debug": "trojan",
            "anti_sandbox": "trojan",
            "execution": "downloader",
            "discovery": "spyware",
        }
        priority = [
            "crypto", "input_capture", "persistence", "process_manipulation",
            "network", "dropper", "anti_debug", "anti_sandbox", "execution", "discovery",
        ]
        for cat in priority:
            if cat in categories:
                family = category_to_family[cat]
                score += 0.08 * len([h for h in features.suspicious_apis if h["category"] == cat])
                break

    if features.strings.get("iocs", {}).get("ransom_note_keywords_found"):
        family = "ransomware"
        score += 0.35

    confidence = max(0.05, min(0.95, score)) if family != "benign" else max(0.5, 1 - score)
    if family == "benign" and score >= 0.2:
        # enough weak signals accumulated that "benign" is no longer a safe default
        family, confidence = "trojan", min(0.6, 0.4 + score)

    return Prediction(
        family=family,
        confidence=round(confidence, 4),
        method="heuristic",
        model_name=None,
        class_probabilities=None,
    )


def _model_predict(features: StaticFeatures) -> Prediction:
    loaded = get_model()
    vector = np.array([vectorize(features)])
    proba = loaded.model.predict_proba(vector)[0]

    # `model.classes_` holds the integer codes the LabelEncoder produced at
    # training time (train.py fits RF/XGB on encoder-transformed labels so
    # XGBoost's multi:softprob, which requires contiguous 0..N-1 integer
    # targets, works correctly). `label_classes` (loaded from
    # label_classes.json, i.e. encoder.classes_) maps each code back to its
    # family name: label_classes[i] is the family for code i.
    model_codes = list(loaded.model.classes_)
    class_names = [
        loaded.label_classes[int(code)] if isinstance(code, (int, np.integer)) else str(code)
        for code in model_codes
    ]

    best_idx = int(np.argmax(proba))
    class_probabilities = {name: round(float(p), 4) for name, p in zip(class_names, proba)}

    return Prediction(
        family=class_names[best_idx],
        confidence=round(float(proba[best_idx]), 4),
        method="ml_model",
        model_name=loaded.model_name,
        class_probabilities=class_probabilities,
    )


def predict(features: StaticFeatures) -> Prediction:
    """
    Main entry point used by app/api/v1/scan.py.

    Prefers the trained model, but only when there's actually PE structure
    for it to reason about: every entry in FEATURE_NAMES (ml/feature_extractor.py)
    is PE-derived (sections, imports, exports, debug/TLS directories), so for
    a non-PE file (a .ps1/.vbs/.js script, or any other non-PE container)
    `vectorize()` produces a near-constant, mostly-zero vector -- the model
    would still return *a* class, but it's an artifact of an out-of-distribution
    input, not a real judgment, and it would silently outrank the heuristic's
    script_indicators-based fileless-malware detection (ml/feature_extractor.py:
    detect_script_indicators), which is the one signal in this pipeline with
    real information for that case. Falling back to the heuristic here keeps
    the family shown, the risk level (app/services/risk_engine.py, which
    already treats script indicators as independent hard evidence like YARA),
    and the AI explanation (ml/explain.py) consistent with each other instead
    of the report contradicting itself.
    """
    loaded = get_model()
    if loaded is not None and features.is_pe:
        try:
            return _model_predict(features)
        except Exception:
            logger.exception("Model inference failed for %r; falling back to heuristic", features.file_name)
    return _heuristic_predict(features)


def predict_file(file_path: str) -> Prediction:
    """Convenience wrapper: extract features from a path and predict in one call."""
    from ml.feature_extractor import extract_static_features

    return predict(extract_static_features(file_path))
