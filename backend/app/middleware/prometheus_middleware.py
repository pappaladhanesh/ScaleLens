"""
prometheus_middleware.py
ASGI middleware that instruments every HTTP request with Prometheus metrics.

Why middleware (not per-route decorators):
  - Automatic coverage: all current and future routes are instrumented
    without any per-endpoint code change.
  - Correct timing: measures wall-clock time across the full async chain
    including await time inside route handlers (DB, Redis, compute).
  - Low overhead: time.perf_counter() is a monotonic, high-resolution
    clock with nanosecond precision and essentially zero CPU cost.

Label normalisation:
  - Endpoint labels use the route template (/api/search/query), not the
    raw path (/api/search/query?term=foo). This prevents label-cardinality
    explosion from query parameters / path variables.
  - Status codes are grouped as strings ("200", "404", "500") to keep
    cardinality manageable while preserving full granularity.

Exclusions:
  - /metrics itself is excluded to avoid self-referential noise.
  - /api/health is excluded because liveness checks should not pollute
    latency percentiles.
"""

from __future__ import annotations

import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Match

from app.core.metrics import (
    HTTP_ERRORS_TOTAL,
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_TOTAL,
)

# Paths that should not be recorded in metrics.
_EXCLUDED_PATHS: frozenset[str] = frozenset({"/metrics", "/api/health"})


class PrometheusMiddleware(BaseHTTPMiddleware):
    """
    Records HTTP request count, latency, and error rate for every
    non-excluded request that passes through the ASGI stack.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # Fast-path: skip excluded endpoints.
        if path in _EXCLUDED_PATHS:
            return await call_next(request)

        # Resolve the route template for clean label cardinality.
        # e.g. /api/capacity/forecast  (not /api/capacity/forecast?...)
        endpoint = self._resolve_route(request)
        method = request.method

        start = time.perf_counter()
        try:
            response: Response = await call_next(request)
        except Exception:
            # Unhandled exception — record as 500 before re-raising.
            elapsed = time.perf_counter() - start
            labels = (method, endpoint, "500")
            HTTP_REQUESTS_TOTAL.labels(*labels).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(*labels).observe(elapsed)
            HTTP_ERRORS_TOTAL.labels(*labels).inc()
            raise

        elapsed = time.perf_counter() - start
        status_code = str(response.status_code)
        labels = (method, endpoint, status_code)

        HTTP_REQUESTS_TOTAL.labels(*labels).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(*labels).observe(elapsed)

        if response.status_code >= 400:
            HTTP_ERRORS_TOTAL.labels(*labels).inc()

        return response

    @staticmethod
    def _resolve_route(request: Request) -> str:
        """
        Walk the app's route table and return the matched route template.
        Falls back to the raw path if no template matches (e.g., 404).
        """
        for route in request.app.routes:
            match, _ = route.matches(request.scope)
            if match == Match.FULL:
                return getattr(route, "path", request.url.path)
        return request.url.path
