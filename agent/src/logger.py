from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

# M3b-P36 — the logger whose `governance_decision` records form the audit trail.
AUDIT_LOGGER = "src.decision_engine"

_STDLIB_LOG_KEYS: frozenset[str] = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "message",
        "taskName",
    }
)


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        record.message = record.getMessage()
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.message,
        }
        for key, val in record.__dict__.items():
            if key not in _STDLIB_LOG_KEYS and not key.startswith("_"):
                payload[key] = val
        return json.dumps(payload, default=str)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger that emits one JSON object per record to stderr."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
    logger.propagate = False
    return logger


@contextmanager
def audit_log(path: Path) -> Iterator[None]:
    """Append each audit record (one JSON object per line) to *path* while open (M3b-P36).

    No logger sets a level, so INFO records are otherwise dropped. Here the audit
    logger is raised to INFO for the file only: its stderr handlers are held at
    WARNING so the terminal stays as quiet as before. Everything is restored on exit.
    """
    logger = get_logger(AUDIT_LOGGER)
    handler = logging.FileHandler(path, mode="a", encoding="utf-8")
    handler.setFormatter(_JsonFormatter())
    streams = [h for h in logger.handlers if h.level == logging.NOTSET]
    level = logger.level
    for stream in streams:
        stream.setLevel(logging.WARNING)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        handler.close()
        logger.setLevel(level)
        for stream in streams:
            stream.setLevel(logging.NOTSET)
