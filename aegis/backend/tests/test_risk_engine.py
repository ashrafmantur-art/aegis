"""Tests for app/services/risk_engine.py -- the policy that turns a family
prediction + YARA matches + static indicators into a single risk_level,
MITRE mapping, and recommended action.

Uses hand-built StaticFeatures/Prediction objects rather than running the
full extraction pipeline -- this is testing risk_engine's decision logic
in isolation, not feature extraction (see test_feature_extractor.py) or
the ML model itself (see ml/training/test.py).
"""

from app.services.risk_engine import assess_risk
from ml.feature_extractor import StaticFeatures
from ml.labels import RECOMMENDED_ACTIONS
from ml.predict import Prediction


def _features(**overrides) -> StaticFeatures:
    defaults = dict(
        file_name="sample.exe",
        file_size=1024,
        file_type="PE32 executable",
        mime_type="application/x-dosexec",
        hashes={"md5": "a", "sha1": "b", "sha256": "c"},
        entropy=5.0,
        is_pe=True,
        strings={"iocs": {"ransom_note_keywords_found": []}},
        suspicious_apis=[],
    )
    defaults.update(overrides)
    return StaticFeatures(**defaults)


def _prediction(**overrides) -> Prediction:
    defaults = dict(family="benign", confidence=0.9, method="ml_model", model_name="rf", class_probabilities=None)
    defaults.update(overrides)
    return Prediction(**defaults)


def test_benign_prediction_with_no_evidence_is_benign():
    result = assess_risk(_features(), _prediction(), [])
    assert result["risk_level"] == "benign"


def test_family_base_risk_is_used_when_no_other_evidence():
    result = assess_risk(_features(), _prediction(family="trojan"), [])
    assert result["risk_level"] == "high"  # FAMILY_BASE_RISK["trojan"]


def test_critical_yara_match_overrides_a_benign_prediction():
    yara_matches = [
        {"rule": "ransomware_pattern", "meta": {"severity": "critical", "mitre_technique": "T1486"}}
    ]
    result = assess_risk(_features(), _prediction(family="benign"), yara_matches)
    assert result["risk_level"] == "critical"
    assert {"id": "T1486", "name": "ransomware_pattern"} in result["mitre_attack"]


def test_yara_severity_never_lowers_risk_only_bumps_up():
    # A "low" severity YARA hit shouldn't drag a "critical" family verdict
    # down -- _bump only moves risk_level up the scale, never down.
    yara_matches = [{"rule": "packed_binary", "meta": {"severity": "low"}}]
    result = assess_risk(_features(), _prediction(family="ransomware"), yara_matches)
    assert result["risk_level"] == "critical"


def test_ransom_note_keywords_force_critical():
    features = _features(strings={"iocs": {"ransom_note_keywords_found": ["bitcoin", "decrypt"]}})
    result = assess_risk(features, _prediction(family="benign"), [])
    assert result["risk_level"] == "critical"


def test_low_confidence_heuristic_guess_is_tempered_down():
    # A 20%-confidence heuristic fallback guess of "rootkit" (normally
    # critical) shouldn't show up as critical with zero corroborating
    # evidence -- that would be an alarming false positive.
    result = assess_risk(
        _features(), _prediction(family="rootkit", method="heuristic", confidence=0.2), []
    )
    assert result["risk_level"] == "low"


def test_tempering_does_not_apply_when_yara_corroborates():
    # Same low-confidence guess, but now there IS hard evidence -- must
    # not be tempered away.
    yara_matches = [{"rule": "rootkit_indicator", "meta": {"severity": "critical"}}]
    result = assess_risk(
        _features(), _prediction(family="rootkit", method="heuristic", confidence=0.2), yara_matches
    )
    assert result["risk_level"] == "critical"


def test_tempering_does_not_apply_to_ml_model_predictions():
    # The tempering rule is specifically for the heuristic fallback's low
    # confidence, not a trained model's -- a model is allowed to be
    # unconfident about a real threat without getting overridden.
    result = assess_risk(
        _features(), _prediction(family="rootkit", method="ml_model", confidence=0.2), []
    )
    assert result["risk_level"] == "critical"


def test_mitre_mapping_aggregates_family_yara_and_suspicious_apis():
    features = _features(
        suspicious_apis=[{"api": "GetAsyncKeyState", "category": "input_capture", "mitre": "T1056.001"}]
    )
    result = assess_risk(features, _prediction(family="keylogger"), [])
    ids = {t["id"] for t in result["mitre_attack"]}
    assert "T1056.001" in ids  # from suspicious_apis
    assert len(ids) >= 1


def test_mitre_mapping_has_no_duplicate_ids():
    features = _features(
        suspicious_apis=[{"api": "InternetOpenA", "category": "network", "mitre": "T1071"}]
    )
    yara_matches = [{"rule": "c2_beacon", "meta": {"mitre_technique": "T1071"}}]
    result = assess_risk(features, _prediction(family="botnet"), yara_matches)
    ids = [t["id"] for t in result["mitre_attack"]]
    assert len(ids) == len(set(ids))


def test_recommended_action_matches_the_final_risk_level():
    result = assess_risk(_features(), _prediction(family="benign"), [])
    assert result["recommended_action"] == RECOMMENDED_ACTIONS["benign"]
