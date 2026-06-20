"""
routes_cache.py
Cache management and observability endpoints.

Why a dedicated router:
  - Keeping cache ops separate from business-logic routes means a clear
    operator surface: a DevOps engineer can hit /api/cache/stats without
    knowing anything about forecasting or search.
  - DELETE /api/cache/invalidate lets a CI pipeline flush stale content
    after a deployment without restarting the application.
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.db import redis_client

router = APIRouter(prefix="/cache", tags=["cache"])


@router.get("/stats", summary="Cache hit/miss statistics")
async def cache_stats() -> dict:
    """
    Return Redis cache metrics.

    Response:
      - hits            : total cache hits since last reset
      - misses          : total cache misses since last reset
      - total_requests  : hits + misses
      - hit_ratio       : percentage of requests served from cache
      - redis_connected : whether the Redis pool is healthy
    """
    return await redis_client.get_metrics()


@router.delete(
    "/invalidate",
    summary="Invalidate cache entries",
    description=(
        "Evict cached responses for one or all modules. "
        "Pass `module=all` to flush everything. "
        "Valid values: all, analytics, capacity, search, interview."
    ),
)
async def invalidate_cache(
    module: str = Query(default="all", description="Module to invalidate"),
) -> dict:
    """
    Cache invalidation endpoint.

    Invalidation strategy:
      - Fine-grained (per-module): preferred in production — avoids a
        thundering-herd where every service simultaneously misses cache.
      - Global flush (all): useful after data migrations or major deploys.

    Uses SCAN-based deletion (not KEYS) to avoid blocking Redis.
    """
    module = module.lower().strip()
    handlers: dict[str, object] = {
        "analytics": redis_client.invalidate_analytics,
        "capacity": redis_client.invalidate_capacity,
        "search": redis_client.invalidate_search,
        "interview": redis_client.invalidate_interview,
        "all": redis_client.invalidate_all,
    }
    if module not in handlers:
        return {
            "success": False,
            "error": f"Unknown module '{module}'. Valid: {list(handlers)}",
        }

    deleted = await handlers[module]()
    return {"success": True, "module": module, "keys_deleted": deleted}


@router.post(
    "/metrics/reset",
    summary="Reset hit/miss counters",
    description="Set cache hit and miss counters back to zero. Useful for benchmarking.",
)
async def reset_metrics() -> dict:
    """Reset hit/miss counters."""
    await redis_client.reset_metrics()
    return {"success": True, "message": "Cache metrics reset to zero."}
