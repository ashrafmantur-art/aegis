"""
ml/preprocessing.py
====================
Turns a list of `StaticFeatures` (or raw feature vectors already computed
by dataset_loader) into a clean numpy matrix ready for scikit-learn /
XGBoost. Kept deliberately simple: Random Forest and XGBoost are both
tree-based and don't need feature scaling, so the main job here is
1) guaranteeing a consistent column order and 2) guarding against NaN/inf
values that malformed samples can produce.
"""

from __future__ import annotations

import numpy as np

from ml.feature_extractor import FEATURE_NAMES, StaticFeatures, vectorize


def features_to_matrix(feature_list: list[StaticFeatures]) -> np.ndarray:
    rows = [vectorize(f) for f in feature_list]
    return clean_matrix(np.array(rows, dtype=np.float64))


def clean_matrix(matrix: np.ndarray) -> np.ndarray:
    """Replace NaN/inf with 0 so a single bad sample can't poison training."""
    return np.nan_to_num(matrix, nan=0.0, posinf=0.0, neginf=0.0)


def train_test_split_matrix(
    X: np.ndarray, y: np.ndarray, test_size: float = 0.2, random_state: int = 42
):
    """Thin wrapper kept here so callers only need to import from ml.preprocessing."""
    from sklearn.model_selection import train_test_split

    return train_test_split(X, y, test_size=test_size, random_state=random_state, stratify=y)


def feature_names() -> list[str]:
    return list(FEATURE_NAMES)
