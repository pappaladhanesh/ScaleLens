"""FastAPI application entrypoint for ScaleLens."""

from __future__ import annotations

import secrets
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.security import APIKeyHeader
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api import (
    routes_analytics,
    routes_benchmarks,
    routes_cache,
    routes_capacity,
    routes_distribution,
    routes_failure,
    routes_interview,
    routes_reports,
    routes_search,
)
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.core.metrics import (
    CACHE_HIT_RATIO,
    CACHE_HITS_TOTAL,
    CACHE_MISSES_TOTAL,
    REDIS_UP,
)
from app.db.mongo import close_mongo_connection, connect_to_mongo
from app.db.redis_client import (
    close_redis_connection,
    connect_to_redis,
)
from app.db.redis_client import (
    get_metrics as redis_metrics,
)
from app.db.redis_client import (
    ping as redis_ping,
)
from app.middleware.logging_middleware import LoggingMiddleware
from app.middleware.prometheus_middleware import PrometheusMiddleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    """
    Manage connection lifecycle for MongoDB and Redis.

    Both are opened on startup and closed cleanly on shutdown.
    Redis failure is non-fatal — the app starts even if Redis is
    unavailable; caching degrades gracefully.
    """
    setup_logging()  # JSON logging — first so startup msgs are formatted
    await connect_to_mongo()
    await connect_to_redis()
    yield
    await close_mongo_connection()
    await close_redis_connection()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ScaleLens API",
        version="1.3.0",
        description=(
            "Distributed Search & Capacity Planner backend — "
            "with Redis caching, Prometheus observability, and Locust benchmarks."
        ),
        lifespan=lifespan,
    )

    # ── Middleware stack (order matters: outermost = first in, last out) ───
    # PrometheusMiddleware must be added AFTER CORSMiddleware so it sees
    # the final response status code (CORS adds headers but doesn't change
    # status codes).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(PrometheusMiddleware)
    app.add_middleware(LoggingMiddleware)

    # ── API key auth dependency ────────────────────────────────────────────
    api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

    async def verify_api_key(api_key: str = Security(api_key_header)):
        if not api_key or not secrets.compare_digest(api_key, settings.api_secret_key):
            raise HTTPException(status_code=403, detail="Could not validate credentials")

    # ── Health endpoint (no auth, used by container orchestrators) ─────────
    @app.get("/api/health", tags=["health"])
    async def health() -> dict:
        """
        Liveness + readiness probe.

        Reports MongoDB and Redis connectivity. Orchestrators use this to
        gate traffic: if Redis is down, cache_enabled=False tells the
        frontend to not show cache statistics.
        """
        redis_ok = await redis_ping()
        return {
            "status": "ok",
            "mongo": "connected",
            "redis": "connected" if redis_ok else "unavailable",
            "cache_enabled": redis_ok,
        }

    # ── Prometheus metrics endpoint (no auth — scraped by Prometheus) ──────
    @app.get("/metrics", tags=["observability"], include_in_schema=False)
    async def metrics() -> PlainTextResponse:
        """
        Expose Prometheus text-format metrics.

        Why unauthenticated:
          Prometheus's scraper cannot present API keys. In production,
          restrict this endpoint at the network layer (firewall / K8s
          NetworkPolicy) rather than the application layer.

        Before serialising, we sync the Redis cache counters into Prometheus
        Gauges so the hit/miss data appears in Grafana without a separate
        exporter.
        """
        # Sync Redis counters → Prometheus gauges on every scrape.
        m = await redis_metrics()
        CACHE_HITS_TOTAL.set(m.get("hits", 0))
        CACHE_MISSES_TOTAL.set(m.get("misses", 0))
        CACHE_HIT_RATIO.set(m.get("hit_ratio", 0.0) / 100.0)  # fraction not %
        REDIS_UP.set(1 if m.get("redis_connected") else 0)

        return PlainTextResponse(
            generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )

    # ── API routers (all behind API-key auth) ──────────────────────────────
    deps = [Depends(verify_api_key)]
    app.include_router(routes_distribution.router, prefix="/api", dependencies=deps)
    app.include_router(routes_analytics.router, prefix="/api", dependencies=deps)
    app.include_router(routes_search.router, prefix="/api", dependencies=deps)
    app.include_router(routes_failure.router, prefix="/api", dependencies=deps)
    app.include_router(routes_capacity.router, prefix="/api", dependencies=deps)
    app.include_router(routes_interview.router, prefix="/api", dependencies=deps)
    app.include_router(routes_cache.router, prefix="/api", dependencies=deps)
    app.include_router(routes_benchmarks.router, prefix="/api", dependencies=deps)
    app.include_router(routes_reports.router, prefix="/api", dependencies=deps)
    return app


app = create_app()
