"""Internal consistency checks for ml/labels.py -- the single source of
truth for malware families, risk levels, MITRE mappings, and recommended
actions, referenced by risk_engine, the frontend's threat-intelligence
page (kept in sync by hand -- see that file's header comment), and the
PDF/report generation. A gap here is a real product bug, not a style
nit, so these are worth asserting on directly rather than trusting it by
inspection.
"""

from ml.labels import (
    FAMILY_BASE_RISK,
    MALWARE_FAMILIES,
    MITRE_ATTACK_MAP,
    RECOMMENDED_ACTIONS,
)

VALID_RISK_LEVELS = {"benign", "low", "medium", "high", "critical"}


def test_every_family_has_a_base_risk():
    for family in MALWARE_FAMILIES:
        assert family in FAMILY_BASE_RISK, f"{family} is missing from FAMILY_BASE_RISK"


def test_every_base_risk_is_a_valid_level():
    for family, risk in FAMILY_BASE_RISK.items():
        assert risk in VALID_RISK_LEVELS, f"{family} has invalid risk level {risk!r}"


def test_every_malicious_family_has_at_least_one_mitre_technique():
    # "benign" deliberately has no entry -- a clean file exhibits no
    # attack technique, so its absence from MITRE_ATTACK_MAP is correct,
    # not a gap. Every actual malware family must have at least one.
    for family in MALWARE_FAMILIES:
        if family == "benign":
            assert family not in MITRE_ATTACK_MAP
            continue
        techniques = MITRE_ATTACK_MAP.get(family, [])
        assert len(techniques) > 0, f"{family} has no MITRE ATT&CK techniques mapped"


def test_mitre_techniques_have_id_and_name():
    for family, techniques in MITRE_ATTACK_MAP.items():
        for t in techniques:
            assert "id" in t and t["id"], f"{family} has a technique missing an id"
            assert "name" in t and t["name"], f"{family} has a technique missing a name"


def test_every_risk_level_has_a_recommended_action():
    # RECOMMENDED_ACTIONS is keyed by risk level (benign/low/medium/high/
    # critical), not by family -- risk_engine.py looks it up by the risk
    # level it just computed, after family -> risk mapping already happened.
    for level in VALID_RISK_LEVELS:
        assert level in RECOMMENDED_ACTIONS, f"{level} is missing from RECOMMENDED_ACTIONS"
        assert len(RECOMMENDED_ACTIONS[level]) > 10  # not just an empty/placeholder string


def test_benign_is_the_only_benign_risk_family():
    # If some other family were accidentally mapped to "benign" risk, a
    # real malware sample could get waved through -- worth guarding
    # explicitly rather than trusting the dict literal.
    benign_families = [f for f, r in FAMILY_BASE_RISK.items() if r == "benign"]
    assert benign_families == ["benign"]
