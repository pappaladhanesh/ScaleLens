"""
logging_config.py
Structured JSON logging for the ScaleLens backend.

Why structured JSON logging:
  - Machine-readable: Datadog, CloudWatch, Grafana Loki, and ELK can
    parse and index JSON fields without custom grok patterns.
  - Queryable: filter by level, request_id, endpoint, or latency_ms
    with a single query instead of regex.
  - Consistent: every log line has the same fields, making dashboards
    and alerts reliable.

Design:
  - A custom JSONFormatter converts every LogRecord to a single-line
    JSON object.
  - The root logger is configured once at application startup via
    setup_logging(), which is called from main.py.
  - A request-scoped context var (REQUEST_ID_CTX) is populated by the
    LoggingMiddleware so every log line during a request carries its ID.
"""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

# ── Request ID context variable ───────────────────────────────────────────────
# Set by LoggingMiddleware for every incoming request so that every log
# statement inside a request handler automatically carries the request ID.
REQUEST_ID_CTX: ContextVar[str] = ContextVar("request_id", default="-")


class JSONFormatter(logging.Formatter):
    """
    Converts Python log records to structured JSON lines.

    Output fields on every record:
      timestamp  — ISO-8601 UTC
      level      — DEBUG / INFO / WARNING / ERROR / CRITICAL
      logger     — dotted logger name (e.g. "app.api.routes_search")
      message    — the formatted log message
      request_id — per-request trace ID from REQUEST_ID_CTX
      *extras    — any kwargs passed to logger.info(..., extra={...})
    """

    def format(self, record: logging.LogRecord) -> str:
        log_obj: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": REQUEST_ID_CTX.get("-"),
        }

        # Include exc_info as a formatted string if present.
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)

        # Merge any extra fields passed via logger.info(..., extra={...}).
        for key, value in record.__dict__.items():
            if key not in {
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
            }:
                log_obj[key] = value

        return json.dumps(log_obj, default=str)


def setup_logging(level: str = "INFO") -> None:
    """
    Configure the root logger with the JSON formatter.

    Call once at application startup (in main.py lifespan).
    Subsequent calls are idempotent (guards against double-initialisation
    in test environments that import main multiple times).
    """
    root = logging.getLogger()

    # Idempotency guard: don't add duplicate handlers.
    if any(
        isinstance(h, logging.StreamHandler) and isinstance(h.formatter, JSONFormatter)
        for h in root.handlers
    ):
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())

    # Replace all existing handlers (e.g., the default basicConfig handler).
    root.handlers = [handler]
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Suppress noisy third-party loggers.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("motor").setLevel(logging.WARNING)
    logging.getLogger("pymongo").setLevel(logging.WARNING)
