"""
logging_middleware.py
ASGI middleware that logs every HTTP request as a structured JSON line.

Why middleware (not per-route decorators):
  - Automatic coverage: every current and future route is logged.
  - Correct timing: wall-clock time includes DB + Redis + compute await time.
  - request_id is injected into the context var here so every downstream
    log statement automatically carries the same ID without being passed
    explicitly.

Log format (one line per request):
  {
    "timestamp": "2025-01-01T12:00:00.000Z",
    "level": "INFO",
    "logger": "scalelens.access",
    "message": "POST /api/capacity/forecast 200 45ms",
    "request_id": "a1b2c3d4",
    "method": "POST",
    "path": "/api/capacity/forecast",
    "status_code": 200,
    "latency_ms": 45.2,
    "client_ip": "172.17.0.1"
  }
"""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logging_config import REQUEST_ID_CTX

logger = logging.getLogger("scalelens.access")

# Endpoints that generate too much noise to log at INFO level.
_SILENT_PATHS: frozenset[str] = frozenset({"/metrics", "/api/health"})


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Injects a per-request ID into the context var and logs the completed
    request with method, path, status code, and latency.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Generate a short request ID (8 hex chars — readable in logs).
        request_id = uuid.uuid4().hex[:8]
        token = REQUEST_ID_CTX.set(request_id)

        start = time.perf_counter()
        try:
            response: Response = await call_next(request)
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
            logger.error(
                "%s %s 500 %sms",
                request.method,
                request.url.path,
                elapsed_ms,
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": 500,
                    "latency_ms": elapsed_ms,
                    "client_ip": self._client_ip(request),
                    "error": str(exc),
                },
            )
            raise
        finally:
            REQUEST_ID_CTX.reset(token)

        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        status_code = response.status_code
        path = request.url.path

        # Add request ID to response headers for client-side correlation.
        response.headers["X-Request-Id"] = request_id

        if path in _SILENT_PATHS:
            return response

        log_fn = logger.warning if status_code >= 400 else logger.info
        log_fn(
            "%s %s %s %sms",
            request.method,
            path,
            status_code,
            elapsed_ms,
            extra={
                "method": request.method,
                "path": path,
                "status_code": status_code,
                "latency_ms": elapsed_ms,
                "client_ip": self._client_ip(request),
            },
        )

        return response

    @staticmethod
    def _client_ip(request: Request) -> str:
        """Return the real client IP, honouring X-Forwarded-For from Nginx."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
