"""
ml/metrics.py
=============
Shared evaluation helpers used by both ml/training/train.py (to compare
Random Forest vs XGBoost) and ml/training/test.py (to re-evaluate a saved
model against a held-out set).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import label_binarize


def compute_metrics(
    y_true: np.ndarray, y_pred: np.ndarray, y_proba: np.ndarray | None, class_labels: list[str]
) -> dict[str, Any]:
    """
    Multi-class metrics using macro averaging (treats every malware family
    as equally important regardless of how many samples it has -- appropriate
    here since a rare-but-severe family like ransomware shouldn't get
    drowned out by a common one like adware).
    """
    metrics: dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=class_labels).tolist(),
        "confusion_matrix_labels": class_labels,
    }

    if y_proba is not None:
        try:
            y_true_bin = label_binarize(y_true, classes=class_labels)
            if y_true_bin.shape[1] == 1:  # only two classes present in this split
                metrics["roc_auc_macro"] = round(
                    float(roc_auc_score(y_true, y_proba[:, 1])), 4
                )
            else:
                metrics["roc_auc_macro"] = round(
                    float(roc_auc_score(y_true_bin, y_proba, average="macro", multi_class="ovr")), 4
                )
        except ValueError as exc:
            # e.g. a class with zero positive samples in this split
            metrics["roc_auc_macro"] = None
            metrics["roc_auc_note"] = str(exc)

    return metrics


def print_report(name: str, metrics: dict[str, Any]) -> None:
    print(f"\n=== {name} ===")
    print(f"Accuracy:         {metrics['accuracy']:.4f}")
    print(f"Precision (macro): {metrics['precision_macro']:.4f}")
    print(f"Recall (macro):    {metrics['recall_macro']:.4f}")
    print(f"F1 (macro):        {metrics['f1_macro']:.4f}")
    if metrics.get("roc_auc_macro") is not None:
        print(f"ROC AUC (macro):   {metrics['roc_auc_macro']:.4f}")
    print("Confusion matrix (rows=true, cols=predicted):")
    labels = metrics["confusion_matrix_labels"]
    print("           " + " ".join(f"{l[:8]:>8}" for l in labels))
    for label, row in zip(labels, metrics["confusion_matrix"]):
        print(f"{label[:10]:>10} " + " ".join(f"{v:>8}" for v in row))


def save_metrics(metrics: dict[str, Any], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(metrics, f, indent=2)


def plot_confusion_matrix(metrics: dict[str, Any], path: str | Path) -> None:
    """Optional: saves a PNG heatmap. No-ops quietly if matplotlib isn't installed."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed -- skipping confusion matrix plot (metrics JSON still saved).")
        return

    cm = np.array(metrics["confusion_matrix"])
    labels = metrics["confusion_matrix_labels"]
    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_yticklabels(labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("True")
    for i in range(len(labels)):
        for j in range(len(labels)):
            ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=8)
    fig.colorbar(im)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
