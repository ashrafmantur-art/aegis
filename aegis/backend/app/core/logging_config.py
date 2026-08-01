"""
app/core/logging_config.py
============================
Configures Python's root logger once, at app startup (called from
app/main.py). Two modes, chosen by ENVIRONMENT:

  * production  -- one JSON object per line to stdout. This is the format
    every common log aggregator (CloudWatch, Datadog, Loki, ELK) expects
    to ingest without a custom parser -- structured fields beat a fragile
    regex over a human-readable string.
  * anything else (dev/test) -- a short, readable line for a terminal.

Deliberately stdlib-only (no structlog/loguru dependency) -- `logging`
already does everything needed here, and every third-party library
(uvicorn, sqlalchemy, celery) logs through it too, so one config covers
the whole process.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from typing import Any

from app.core.config import settings

_RESERVED = frozenset(logging.LogRecord("", 0, "", 0, "", (), None).__dict__.keys())


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        # Anything passed via logger.info("...", extra={...}) rides along too.
        for key, value in record.__dict__.items():
            if key not in _RESERVED and key not in payload:
                try:
                    json.dumps(value)  # skip non-serializable extras rather than crash logging itself
                    payload[key] = value
                except TypeError:
                    payload[key] = repr(value)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    root = logging.getLogger()
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if settings.ENVIRONMENT == "production":
        handler.setFormatter(JsonFormatter())
        root.setLevel(logging.INFO)
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s", datefmt="%H:%M:%S")
        )
        root.setLevel(logging.DEBUG)

    root.addHandler(handler)

    # Quiet down noisy third-party loggers that aren't useful at INFO/DEBUG
    # in normal operation -- SQL query spam and access-log duplication.
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.INFO)
