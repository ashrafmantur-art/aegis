"""
ml/training/train.py
=====================
Trains a Random Forest and an XGBoost classifier on the labeled dataset,
compares them on a held-out test split, and saves the better model (by
macro F1) as the artifact ml/predict.py serves in production.

Usage (from backend/):

    python -m ml.training.train
    python -m ml.training.train --raw-dir ml/datasets/raw --limit-per-class 500
    python -m ml.training.train --rebuild-cache

Before running this against real data, read ml/README.md -- in particular
the note about where to get a labeled dataset, since EMBER itself only
ships binary benign/malicious labels, not the 12 family labels this
project classifies.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# Allow running as `python ml/training/train.py` as well as `python -m ml.training.train`
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

from ml.dataset_loader import load_dataset
from ml.labels import MALWARE_FAMILIES
from ml.metrics import compute_metrics, plot_confusion_matrix, print_report, save_metrics
from ml.preprocessing import feature_names, train_test_split_matrix

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
REPORTS_DIR = Path(__file__).resolve().parents[1] / "models" / "reports"


def train_random_forest(X_train, y_train) -> RandomForestClassifier:
    clf = RandomForestClassifier(
        n_estimators=300,
        max_depth=20,
        min_samples_leaf=2,
        class_weight="balanced",
        n_jobs=-1,
        random_state=42,
    )
    clf.fit(X_train, y_train)
    return clf


def train_xgboost(X_train, y_train, num_classes: int):
    try:
        from xgboost import XGBClassifier
    except ImportError:
        print("xgboost is not installed (pip install xgboost) -- skipping XGBoost, "
              "Random Forest will be used as the only candidate.")
        return None

    clf = XGBClassifier(
        n_estimators=400,
        max_depth=8,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        objective="multi:softprob",
        num_class=num_classes,
        eval_metric="mlogloss",
        n_jobs=-1,
        random_state=42,
    )
    clf.fit(X_train, y_train)
    return clf


def main():
    parser = argparse.ArgumentParser(description="Train the AI Based Malware Detection malware family classifier")
    parser.add_argument("--raw-dir", default="ml/datasets/raw")
    parser.add_argument("--cache-path", default="ml/datasets/processed/features.csv")
    parser.add_argument("--rebuild-cache", action="store_true")
    parser.add_argument("--limit-per-class", type=int, default=None)
    parser.add_argument("--test-size", type=float, default=0.2)
    args = parser.parse_args()

    print(f"Loading dataset from {args.raw_dir} (cache: {args.cache_path}) ...")
    X, y_raw, _paths = load_dataset(
        raw_dir=args.raw_dir,
        cache_path=args.cache_path,
        force_rebuild=args.rebuild_cache,
        limit_per_class=args.limit_per_class,
    )
    print(f"Loaded {X.shape[0]} samples, {X.shape[1]} features.")
    class_counts = {label: int((y_raw == label).sum()) for label in sorted(set(y_raw))}
    print(f"Class distribution: {class_counts}")
    if X.shape[0] < 40:
        print(
            "\nWARNING: fewer than 40 total samples. This is enough to smoke-test the "
            "pipeline end-to-end but far too small to trust the resulting metrics. "
            "Run ml/datasets/generate_demo_dataset.py for a quick synthetic corpus, or "
            "point --raw-dir at a real labeled dataset. See ml/README.md.\n"
        )

    encoder = LabelEncoder()
    encoder.fit(MALWARE_FAMILIES)  # fixed class order regardless of what's present in this split
    y = encoder.transform(y_raw)

    X_train, X_test, y_train, y_test = train_test_split_matrix(X, y, test_size=args.test_size)

    present_labels = sorted(set(y_raw))
    candidates = {}

    print("\nTraining Random Forest...")
    t0 = time.time()
    rf = train_random_forest(X_train, y_train)
    print(f"  done in {time.time() - t0:.1f}s")
    rf_pred = rf.predict(X_test)
    rf_proba = rf.predict_proba(X_test)
    rf_metrics = compute_metrics(
        encoder.inverse_transform(y_test), encoder.inverse_transform(rf_pred), rf_proba,
        class_labels=sorted(set(encoder.inverse_transform(y_test)) | set(encoder.inverse_transform(rf_pred))),
    )
    print_report("Random Forest", rf_metrics)
    candidates["random_forest"] = (rf, rf_metrics)

    print("\nTraining XGBoost...")
    t0 = time.time()
    xgb = train_xgboost(X_train, y_train, num_classes=len(MALWARE_FAMILIES))
    if xgb is not None:
        print(f"  done in {time.time() - t0:.1f}s")
        xgb_pred = xgb.predict(X_test)
        xgb_proba = xgb.predict_proba(X_test)
        xgb_metrics = compute_metrics(
            encoder.inverse_transform(y_test), encoder.inverse_transform(xgb_pred), xgb_proba,
            class_labels=sorted(set(encoder.inverse_transform(y_test)) | set(encoder.inverse_transform(xgb_pred))),
        )
        print_report("XGBoost", xgb_metrics)
        candidates["xgboost"] = (xgb, xgb_metrics)

    best_name = max(candidates, key=lambda name: candidates[name][1]["f1_macro"])
    best_model, best_metrics = candidates[best_name]
    print(f"\nBest model by macro F1: {best_name} (F1={best_metrics['f1_macro']})")

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    joblib.dump(best_model, MODEL_DIR / "best_model.joblib")
    with open(MODEL_DIR / "label_classes.json", "w") as f:
        json.dump(list(encoder.classes_), f)

    metadata = {
        "model_name": best_name,
        "feature_names": feature_names(),
        "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "n_train_samples": int(X_train.shape[0]),
        "n_test_samples": int(X_test.shape[0]),
        "metrics": best_metrics,
    }
    with open(MODEL_DIR / "model_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    for name, (_, metrics) in candidates.items():
        save_metrics(metrics, REPORTS_DIR / f"{name}_metrics.json")
        plot_confusion_matrix(metrics, REPORTS_DIR / f"{name}_confusion_matrix.png")

    print(f"\nSaved best model to {MODEL_DIR / 'best_model.joblib'}")
    print("Restart (or let --reload pick up) the FastAPI app to serve the new model.")


if __name__ == "__main__":
    main()
