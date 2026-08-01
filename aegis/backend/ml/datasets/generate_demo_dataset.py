"""
ml/datasets/generate_demo_dataset.py
=====================================
Generates a small SYNTHETIC feature cache so you can run the full
train -> evaluate -> serve pipeline end-to-end with zero setup, before
plugging in a real dataset.

Important: this script does NOT generate real or fake executables/malware.
It writes directly to the numeric feature-cache CSV format that
ml/dataset_loader.py produces from real files (see FEATURE_NAMES in
ml/feature_extractor.py) -- i.e. it skips straight to "pretend we already
parsed a bunch of PE files and got these numbers". Each class's numbers
are drawn from a distribution that loosely reflects real-world static
indicators for that family (e.g. ransomware rows get high crypto-API and
entropy signals; adware rows look close to benign). This is only useful
for validating that the pipeline code works end-to-end (shapes, training,
metrics, serialization, serving). Accuracy numbers from this data are
meaningless and MUST NOT be reported as real model performance.

For an actually useful model, replace this with real data:

  * EMBER (https://github.com/elastic/ember) -- ~1.1M PE files, but only
    BINARY benign/malicious labels, no family labels. Good for a first-
    stage "is this malicious at all" filter.
  * SOREL-20M -- ~20M samples with some tagging, larger download.
  * MalwareBazaar (abuse.ch) -- samples tagged with family/signature names
    you can bucket into this project's 12 families.
  * Your own curated + labeled corpus.

Then point ml/dataset_loader.py's directory-per-class loader at the real
raw files instead of using this cache (delete
ml/datasets/processed/features.csv and run train.py with --raw-dir
pointed at your real corpus).

Usage (from backend/):

    python ml/datasets/generate_demo_dataset.py --samples-per-class 60
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd

from ml.feature_extractor import FEATURE_NAMES
from ml.labels import MALWARE_FAMILIES

rng = np.random.default_rng(42)


# Per-family (mean, std) for a subset of the most discriminative features;
# every other feature falls back to a mild benign-like default with noise.
FAMILY_PROFILES: dict[str, dict[str, tuple[float, float]]] = {
    "benign": {
        "num_suspicious_apis": (0.5, 0.8), "overall_entropy": (5.8, 0.6),
        "has_high_entropy_section": (0.05, 0.1), "is_signed": (0.6, 0.4),
    },
    "adware": {
        "num_suspicious_apis": (2, 1.5), "overall_entropy": (6.2, 0.6),
        "category_network": (2, 1.5), "is_signed": (0.3, 0.4),
    },
    "downloader": {
        "num_suspicious_apis": (4, 2), "overall_entropy": (6.5, 0.7),
        "category_network": (3, 1.5), "category_execution": (2, 1),
    },
    "spyware": {
        "num_suspicious_apis": (5, 2), "category_discovery": (2, 1),
        "category_network": (2, 1.5), "overall_entropy": (6.3, 0.6),
    },
    "trojan": {
        "num_suspicious_apis": (7, 2.5), "category_process_manipulation": (3, 1.5),
        "category_anti_debug": (2, 1), "overall_entropy": (6.8, 0.6),
    },
    "virus": {
        "num_suspicious_apis": (6, 2.5), "category_process_manipulation": (2, 1),
        "overall_entropy": (6.6, 0.7), "num_sections": (7, 2),
    },
    "dropper": {
        "num_suspicious_apis": (6, 2), "category_dropper": (3, 1.5),
        "has_high_entropy_section": (0.7, 0.3), "overall_entropy": (7.1, 0.5),
    },
    "botnet": {
        "num_suspicious_apis": (7, 2), "category_network": (4, 1.5),
        "category_execution": (2, 1), "overall_entropy": (6.7, 0.6),
    },
    "backdoor": {
        "num_suspicious_apis": (8, 2.5), "category_persistence": (3, 1.5),
        "category_network": (3, 1.5), "overall_entropy": (6.9, 0.6),
    },
    "rootkit": {
        "num_suspicious_apis": (7, 2.5), "category_persistence": (3, 1.5),
        "category_anti_debug": (3, 1.5), "has_high_entropy_section": (0.6, 0.3),
    },
    "keylogger": {
        "num_suspicious_apis": (6, 2), "category_input_capture": (4, 1.5),
        "category_network": (2, 1), "overall_entropy": (6.4, 0.6),
    },
    "ransomware": {
        "num_suspicious_apis": (8, 2.5), "category_crypto": (4, 1.5),
        "has_high_entropy_section": (0.85, 0.2), "overall_entropy": (7.4, 0.4),
        "has_ransom_keywords": (0.8, 0.3),
    },
    "cryptominer": {
        "num_suspicious_apis": (3, 1.5), "overall_entropy": (7.0, 0.5),
        "has_high_entropy_section": (0.5, 0.3), "category_network": (2, 1),
    },
    "worm": {
        # Static signature this project's heuristic (ml/predict.py) also
        # keys on: network + dropper/self-copy categories together, which
        # is what static propagation code looks like without dynamic
        # analysis to observe the actual spreading.
        "num_suspicious_apis": (7, 2.5), "category_network": (3.5, 1.5),
        "category_dropper": (3, 1.5), "overall_entropy": (6.6, 0.6),
    },
    "loader": {
        # Deliberately low API *diversity* (a minimal stage-and-execute
        # stub, not a full-featured payload) but high entropy/packing --
        # its only real job is decrypting/unpacking the next stage.
        "num_suspicious_apis": (2.5, 1), "category_process_manipulation": (2, 1),
        "has_high_entropy_section": (0.75, 0.2), "overall_entropy": (7.2, 0.4),
    },
    "fileless_malware": {
        # Caveat (see ml/predict.py:predict): this project's *serving* path
        # never actually asks the PE-trained model about fileless malware --
        # a fileless sample has no PE structure by definition, so
        # ml/predict.py routes it straight to the heuristic's
        # script_indicators check instead. This profile exists only so
        # training/evaluation (ml/training/train.py, ml/training/test.py)
        # has a complete, crash-free label set with all MALWARE_FAMILIES
        # represented -- it does not mean the trained model is actually
        # used to detect fileless malware in production.
        "num_suspicious_apis": (1.5, 1), "overall_entropy": (7.3, 0.4),
        "has_high_entropy_section": (0.6, 0.3), "category_execution": (1.5, 1),
    },
}


def _sample_row(family: str) -> dict[str, float]:
    try:
        profile = FAMILY_PROFILES[family]
    except KeyError as exc:
        raise KeyError(
            f"No synthetic FAMILY_PROFILES entry for {family!r}. "
            f"ml/labels.py:MALWARE_FAMILIES and this script's FAMILY_PROFILES must stay "
            f"in sync -- add a profile for {family!r} above (see the other entries for the shape)."
        ) from exc
    row = {}
    for name in FEATURE_NAMES:
        if name in profile:
            mean, std = profile[name]
            value = rng.normal(mean, std)
        elif name == "file_size":
            value = rng.normal(400_000, 150_000)
        elif name == "is_pe":
            value = 1.0
        elif name == "num_sections":
            value = rng.normal(5, 1.5)
        elif name == "max_section_entropy":
            value = rng.normal(6.5, 1.0)
        elif name == "avg_section_entropy":
            value = rng.normal(5.5, 1.0)
        elif name == "timestamp_year":
            value = rng.integers(2015, 2025)
        elif name.startswith("category_") or name.startswith("num_"):
            value = max(0, rng.normal(0.5, 0.7))
        elif name.startswith("has_") or name in ("has_debug_dir", "has_resources", "has_tls"):
            value = 1.0 if rng.random() > 0.5 else 0.0
        else:
            value = max(0.0, rng.normal(0.3, 0.3))

        if name.startswith(("num_", "category_")):
            value = max(0.0, round(value))
        if name in ("is_pe", "is_signed", "has_high_entropy_section", "has_debug_dir",
                     "has_resources", "has_tls", "has_ransom_keywords"):
            value = 1.0 if value >= 0.5 else 0.0
        row[name] = float(value)
    return row


def generate(samples_per_class: int, out_path: Path) -> pd.DataFrame:
    rows = []
    for family in MALWARE_FAMILIES:
        for i in range(samples_per_class):
            row = _sample_row(family)
            row["label"] = family
            row["source_path"] = f"<synthetic>/{family}/sample_{i}.demo"
            rows.append(row)
    df = pd.DataFrame(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    return df


def main():
    parser = argparse.ArgumentParser(description="Generate a synthetic feature cache for pipeline smoke-testing")
    parser.add_argument("--samples-per-class", type=int, default=60)
    parser.add_argument("--out", default="ml/datasets/processed/features.csv")
    args = parser.parse_args()

    out_path = Path(args.out)
    df = generate(args.samples_per_class, out_path)
    print(f"Wrote {len(df)} synthetic rows ({args.samples_per_class} per class x {len(MALWARE_FAMILIES)} classes)")
    print(f"-> {out_path}")
    print("\nThis is synthetic data for pipeline validation only. See the module")
    print("docstring in this file for how to plug in a real dataset before trusting")
    print("any accuracy numbers produced by ml/training/train.py against this cache.")
    print("\nNext step:")
    print(f"  python -m ml.training.train --cache-path {out_path}")


if __name__ == "__main__":
    main()
