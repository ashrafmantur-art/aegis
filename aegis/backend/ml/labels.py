"""
Canonical label definitions shared by the training pipeline, the serving
pipeline (ml/predict.py), and the API layer (app/api/v1/scan.py).

Keeping this in one place guarantees the class index a model was trained
with always means the same thing at inference time.
"""

from __future__ import annotations

# Order matters: this is the fixed class index used by the label encoder
# -- so it matters for *training a new model* (ml/training/train.py).
# It does NOT need to match what an already-trained artifact
# (ml/models/best_model.joblib) knows about: that model only ever
# predicts classes from ml/models/label_classes.json, the encoder
# snapshot saved at training time, regardless of what's appended here.
# Adding "worm"/"loader"/"fileless_malware" below makes them available to
# the heuristic fallback (ml/predict.py's _heuristic_predict, which reads
# `features` directly, not a fixed-index vector) and to reporting/labels
# immediately; a currently-loaded trained model will only start
# *predicting* them after being retrained on data that includes them.
MALWARE_FAMILIES: list[str] = [
    "benign",
    "trojan",
    "virus",
    "worm",
    "spyware",
    "rootkit",
    "backdoor",
    "ransomware",
    "downloader",
    "dropper",
    "loader",
    "botnet",
    "keylogger",
    "adware",
    "cryptominer",
    "fileless_malware",
]

# Coarse risk bucket per family, used when we have a prediction but want a
# simple traffic-light severity for the dashboard. Confidence still shifts
# the final risk level up/down a notch (see app/services/risk_engine.py).
FAMILY_BASE_RISK: dict[str, str] = {
    "benign": "benign",
    "adware": "low",
    "downloader": "medium",
    "spyware": "medium",
    "keylogger": "high",
    "trojan": "high",
    "virus": "high",
    "worm": "high",
    "dropper": "high",
    "loader": "high",
    "botnet": "high",
    "fileless_malware": "high",
    "backdoor": "critical",
    "rootkit": "critical",
    "ransomware": "critical",
    "cryptominer": "medium",
}

# Representative MITRE ATT&CK (Enterprise) techniques associated with each
# family. This is intentionally a small, well-known set of techniques per
# family for threat-intel context on the report -- not an exhaustive
# behavioral mapping (that requires dynamic analysis, which this static
# engine does not perform).
MITRE_ATTACK_MAP: dict[str, list[dict[str, str]]] = {
    "trojan": [
        {"id": "T1204", "name": "User Execution"},
        {"id": "T1055", "name": "Process Injection"},
    ],
    "virus": [
        {"id": "T1204", "name": "User Execution"},
        {"id": "T1546", "name": "Event Triggered Execution"},
    ],
    "worm": [
        {"id": "T1091", "name": "Replication Through Removable Media"},
        {"id": "T1210", "name": "Exploitation of Remote Services"},
    ],
    "spyware": [
        {"id": "T1113", "name": "Screen Capture"},
        {"id": "T1005", "name": "Data from Local System"},
    ],
    "rootkit": [
        {"id": "T1014", "name": "Rootkit"},
        {"id": "T1547", "name": "Boot or Logon Autostart Execution"},
    ],
    "backdoor": [
        {"id": "T1071", "name": "Application Layer Protocol"},
        {"id": "T1547", "name": "Boot or Logon Autostart Execution"},
    ],
    "ransomware": [
        {"id": "T1486", "name": "Data Encrypted for Impact"},
        {"id": "T1490", "name": "Inhibit System Recovery"},
    ],
    "downloader": [
        {"id": "T1105", "name": "Ingress Tool Transfer"},
    ],
    "dropper": [
        {"id": "T1105", "name": "Ingress Tool Transfer"},
        {"id": "T1027", "name": "Obfuscated Files or Information"},
    ],
    "loader": [
        {"id": "T1620", "name": "Reflective Code Loading"},
        {"id": "T1027", "name": "Obfuscated Files or Information"},
    ],
    "fileless_malware": [
        {"id": "T1059.001", "name": "Command and Scripting Interpreter: PowerShell"},
        {"id": "T1620", "name": "Reflective Code Loading"},
    ],
    "botnet": [
        {"id": "T1071", "name": "Application Layer Protocol"},
        {"id": "T1059", "name": "Command and Scripting Interpreter"},
    ],
    "keylogger": [
        {"id": "T1056.001", "name": "Input Capture: Keylogging"},
    ],
    "adware": [
        {"id": "T1176", "name": "Browser Extensions"},
    ],
    "cryptominer": [
        {"id": "T1496", "name": "Resource Hijacking"},
    ],
}

RECOMMENDED_ACTIONS: dict[str, str] = {
    "benign": "No action required. File does not exhibit malicious static indicators.",
    "low": "Low risk. Monitor; rescan if the file's behavior changes or it originates from an untrusted source.",
    "medium": "Quarantine the file and avoid execution until a deeper (dynamic/sandbox) analysis is performed.",
    "high": "Quarantine immediately, isolate the host that received it, and block the associated hashes at the network/EDR level.",
    "critical": "Treat as an active threat: isolate the endpoint from the network, quarantine the file, rotate any credentials that may have been exposed, and escalate to incident response.",
}


def risk_rank(level: str) -> int:
    order = ["benign", "low", "medium", "high", "critical"]
    return order.index(level) if level in order else 0
