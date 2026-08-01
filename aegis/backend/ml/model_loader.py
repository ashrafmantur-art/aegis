"""
ml/model_loader.py
===================
Loads the trained model + label encoder saved by ml/training/train.py.
Cached at module level so the FastAPI process only loads the model once
(loading a joblib RF/XGB model is not free -- you don't want to do it on
every request).

Import this from ml/predict.py, not directly from the API layer, so there
is exactly one place that knows the on-disk artifact layout.
"""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib

logger = logging.getLogger("aegis.ml.model_loader")

DEFAULT_MODEL_DIR = Path(__file__).parent / "models"


@dataclass
class LoadedModel:
    model: Any
    label_classes: list[str]
    model_name: str
    feature_names: list[str]
    metadata: dict[str, Any]


_lock = threading.Lock()
_cache: LoadedModel | None = None
_load_attempted = False


def is_model_available(model_dir: str | Path = DEFAULT_MODEL_DIR) -> bool:
    model_dir = Path(model_dir)
    return (model_dir / "best_model.joblib").exists() and (model_dir / "label_classes.json").exists()


def get_model(model_dir: str | Path = DEFAULT_MODEL_DIR, force_reload: bool = False) -> LoadedModel | None:
    """
    Returns the loaded model, or None if no trained artifact exists yet
    (e.g. before the user has run ml/training/train.py). Callers must
    handle the None case -- see ml/predict.py's heuristic fallback.
    """
    global _cache, _load_attempted
    with _lock:
        if _cache is not None and not force_reload:
            return _cache
        if _load_attempted and not force_reload:
            return None  # avoid retrying a load every request if it already failed once

        _load_attempted = True
        model_dir = Path(model_dir)
        if not is_model_available(model_dir):
            return None

        try:
            model = joblib.load(model_dir / "best_model.joblib")
            with open(model_dir / "label_classes.json") as f:
                label_classes = json.load(f)
            metadata = {}
            meta_path = model_dir / "model_metadata.json"
            if meta_path.exists():
                with open(meta_path) as f:
                    metadata = json.load(f)
            _cache = LoadedModel(
                model=model,
                label_classes=label_classes,
                model_name=metadata.get("model_name", "unknown"),
                feature_names=metadata.get("feature_names", []),
                metadata=metadata,
            )
            logger.info(
                "Loaded ML model %r from %s (%d classes)",
                _cache.model_name, model_dir, len(label_classes),
            )
            return _cache
        except Exception:
            logger.exception("Failed to load model from %s; predictions will use the heuristic fallback", model_dir)
            return None
