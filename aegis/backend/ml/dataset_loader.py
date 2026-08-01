"""
ml/dataset_loader.py
=====================
Loads a labeled malware corpus and turns it into (X, y) ready for
ml/training/train.py.

Expected directory layout (one sub-folder per family, matching
ml.labels.MALWARE_FAMILIES exactly):

    datasets/
      raw/
        benign/       *.exe, *.dll, ...
        trojan/       ...
        ransomware/   ...
        ...

A minimal working corpus can be generated with
`python ml/datasets/generate_demo_dataset.py` -- see that script and
ml/README.md for how to point this at a real dataset (EMBER, SOREL-20M,
MalwareBazaar, or your own labeled samples) instead.

Feature extraction is the slow part (parsing every PE with pefile/LIEF), so
results are cached to a Parquet/CSV file the first time and reused after
that. Delete the cache file to force a re-extraction (e.g. after changing
FEATURE_NAMES).
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from ml.feature_extractor import FEATURE_NAMES, extract_static_features, vectorize
from ml.labels import MALWARE_FAMILIES

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".exe", ".dll", ".sys", ".scr", ".ocx", ".cpl", ".bin"}


def _iter_labeled_files(raw_dir: Path):
    for family in MALWARE_FAMILIES:
        family_dir = raw_dir / family
        if not family_dir.is_dir():
            continue
        for path in family_dir.rglob("*"):
            if path.is_file() and (path.suffix.lower() in SUPPORTED_EXTENSIONS or path.suffix == ""):
                yield path, family


def build_feature_cache(raw_dir: str | Path, cache_path: str | Path, limit_per_class: int | None = None) -> pd.DataFrame:
    """
    Walk `raw_dir` (directory-per-class layout), extract static features for
    every file, and write a flat feature table to `cache_path` (CSV).
    Returns the resulting DataFrame.
    """
    raw_dir = Path(raw_dir)
    cache_path = Path(cache_path)
    if not raw_dir.exists():
        raise FileNotFoundError(
            f"{raw_dir} does not exist. Run ml/datasets/generate_demo_dataset.py "
            "for a quick smoke-test corpus, or point this at a real labeled dataset "
            "(see ml/README.md)."
        )

    rows: list[dict] = []
    counts: dict[str, int] = {family: 0 for family in MALWARE_FAMILIES}

    for path, family in _iter_labeled_files(raw_dir):
        if limit_per_class is not None and counts[family] >= limit_per_class:
            continue
        try:
            features = extract_static_features(str(path))
            vector = vectorize(features)
        except Exception as exc:  # malformed sample -- skip, don't crash the whole run
            logger.warning("Skipping %s: %s", path, exc)
            continue

        row = dict(zip(FEATURE_NAMES, vector))
        row["label"] = family
        row["source_path"] = str(path)
        rows.append(row)
        counts[family] += 1

    if not rows:
        raise RuntimeError(
            f"No samples found under {raw_dir}. Expected sub-folders named after "
            f"{MALWARE_FAMILIES}."
        )

    df = pd.DataFrame(rows)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_path, index=False)
    logger.info("Wrote feature cache: %s (%d samples) — class counts: %s", cache_path, len(df), counts)
    return df


def load_dataset(
    raw_dir: str | Path = "ml/datasets/raw",
    cache_path: str | Path = "ml/datasets/processed/features.csv",
    force_rebuild: bool = False,
    limit_per_class: int | None = None,
) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """
    Returns (X, y, source_paths). Uses the cached CSV if present unless
    `force_rebuild=True`.
    """
    cache_path = Path(cache_path)
    if cache_path.exists() and not force_rebuild:
        df = pd.read_csv(cache_path)
    else:
        df = build_feature_cache(raw_dir, cache_path, limit_per_class=limit_per_class)

    missing = set(FEATURE_NAMES) - set(df.columns)
    if missing:
        raise ValueError(
            f"Feature cache at {cache_path} is missing columns {missing} -- "
            "likely stale after a FEATURE_NAMES change. Re-run with force_rebuild=True."
        )

    X = df[FEATURE_NAMES].to_numpy(dtype=np.float64)
    y = df["label"].to_numpy()
    paths = df["source_path"].tolist() if "source_path" in df.columns else [""] * len(df)
    return X, y, paths


def load_precomputed_csv(csv_path: str | Path) -> tuple[np.ndarray, np.ndarray]:
    """
    Load a dataset that already has one column per FEATURE_NAMES entry plus
    a `label` column -- useful for large-scale offline extraction (e.g. a
    Spark/batch job) that writes features directly instead of going through
    build_feature_cache().
    """
    df = pd.read_csv(csv_path)
    missing = set(FEATURE_NAMES) - set(df.columns)
    if missing:
        raise ValueError(f"{csv_path} is missing required columns: {missing}")
    X = df[FEATURE_NAMES].to_numpy(dtype=np.float64)
    y = df["label"].to_numpy()
    return X, y
