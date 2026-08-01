"""
app/services/yara_engine.py
============================
Compiles the .yar rules in app/yara_rules/ once (rules are compiled at
first use and cached — compiling YARA rules is not free) and scans
uploaded files against them.

Degrades gracefully: if yara-python isn't installed, or the rules
directory is empty/missing, scanning simply returns no matches instead of
crashing the endpoint -- YARA is one signal among several in the final
risk score, not a hard dependency.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any

from app.core.config import settings

try:
    import yara
except ImportError:  # pragma: no cover
    yara = None

logger = logging.getLogger("aegis.yara_engine")

_lock = threading.Lock()
_compiled_rules = None
_compile_attempted = False


def _rules_dir() -> Path:
    return Path(settings.YARA_RULES_DIR)


def _compile_rules():
    global _compiled_rules, _compile_attempted
    with _lock:
        if _compiled_rules is not None or _compile_attempted:
            return _compiled_rules
        _compile_attempted = True

        if yara is None:
            logger.warning("yara-python is not installed; YARA matching disabled.")
            return None

        rules_dir = _rules_dir()
        rule_files = sorted(rules_dir.glob("*.yar")) + sorted(rules_dir.glob("*.yara"))
        if not rule_files:
            logger.warning("No .yar rule files found in %s; YARA matching disabled.", rules_dir)
            return None

        filepaths = {f"namespace_{i}": str(path) for i, path in enumerate(rule_files)}
        try:
            _compiled_rules = yara.compile(filepaths=filepaths)
            logger.info("Compiled %d YARA rule file(s) from %s", len(rule_files), rules_dir)
        except yara.SyntaxError:
            logger.exception("Failed to compile YARA rules from %s", rules_dir)
            _compiled_rules = None
        return _compiled_rules


def scan_bytes(data: bytes, timeout_seconds: int = 10) -> list[dict[str, Any]]:
    """Returns a list of {rule, tags, meta} for every matching rule."""
    rules = _compile_rules()
    if rules is None:
        return []

    try:
        matches = rules.match(data=data, timeout=timeout_seconds)
    except Exception:
        logger.exception("YARA scan failed")
        return []

    return [
        {
            "rule": match.rule,
            "tags": list(match.tags),
            "meta": dict(match.meta),
        }
        for match in matches
    ]


def is_available() -> bool:
    return _compile_rules() is not None
