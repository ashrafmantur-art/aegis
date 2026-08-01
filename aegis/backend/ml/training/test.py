"""
ml/training/test.py
====================
Re-evaluates the currently saved model (ml/models/best_model.joblib)
against a dataset -- useful for checking performance on a fresh holdout
set that wasn't part of training, without re-running train.py.

Usage (from backend/):

    python -m ml.training.test --raw-dir ml/datasets/raw_holdout
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np

from ml.dataset_loader import load_dataset
from ml.metrics import compute_metrics, plot_confusion_matrix, print_report, save_metrics
from ml.model_loader import get_model, is_model_available

REPORTS_DIR = Path(__file__).resolve().parents[1] / "models" / "reports"


def main():
    parser = argparse.ArgumentParser(description="Evaluate the saved AI Based Malware Detection model on a dataset")
    parser.add_argument("--raw-dir", default="ml/datasets/raw")
    parser.add_argument("--cache-path", default="ml/datasets/processed/test_features.csv")
    parser.add_argument("--rebuild-cache", action="store_true")
    args = parser.parse_args()

    if not is_model_available():
        print(
            "No trained model found at ml/models/best_model.joblib. "
            "Run `python -m ml.training.train` first."
        )
        raise SystemExit(1)

    loaded = get_model()
    print(f"Loaded model: {loaded.model_name}")

    X, y_true, _paths = load_dataset(
        raw_dir=args.raw_dir, cache_path=args.cache_path, force_rebuild=args.rebuild_cache
    )
    print(f"Evaluating on {X.shape[0]} samples...")

    y_pred_idx = loaded.model.predict(X)
    y_proba = loaded.model.predict_proba(X)
    # See ml/predict.py::_model_predict for why this mapping through
    # label_classes.json (not just casting the code to str) is required.
    y_pred = [
        loaded.label_classes[int(code)] if isinstance(code, (int, np.integer)) else str(code)
        for code in y_pred_idx
    ]

    labels = sorted(set(y_true) | set(y_pred))
    metrics = compute_metrics(y_true, y_pred, y_proba, class_labels=labels)
    print_report(f"{loaded.model_name} (held-out evaluation)", metrics)

    save_metrics(metrics, REPORTS_DIR / "holdout_metrics.json")
    plot_confusion_matrix(metrics, REPORTS_DIR / "holdout_confusion_matrix.png")
    print(f"\nSaved report to {REPORTS_DIR / 'holdout_metrics.json'}")


if __name__ == "__main__":
    main()
