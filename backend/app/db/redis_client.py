"""
redis_client.py
Production-grade Redis cache layer for ScaleLens.

Design decisions:
  - Single shared connection pool (not a new connection per request).
    Avoids TCP handshake overhead on every API call.
  - hiredis C-extension is used automatically when installed for fast
    protocol parsing.
  - All keys are namespaced under "sl:" to avoid collisions if the Redis
    instance is shared with other services.
  - Hit/miss metrics are tracked atomically in Redis itself (INCR is
    atomic), so they survive process restarts and work correctly in
    multi-worker deployments.
  - Cache failures degrade gracefully — if Redis is unavailable, requests
    fall through to the origin service rather than returning 500s.
  - TTLs are tuned per data-class: interview content is immutable (long TTL),
    analytics need fresh data (short TTL), forecasts are deterministic for
    a given input (medium TTL).
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# ── Cache TTLs (seconds) ──────────────────────────────────────────────────────
# Explanation of each choice:
#   analytics  : 60 s  — DB aggregate; stale for ≤1 min is fine; short to
#                         reflect new simulations quickly.
#   forecast   : 300 s — computation is deterministic for a given workload;
#                         5 min avoids recomputing the same inputs repeatedly.
#   search     : 120 s — query results depend on the inverted index built in
#                         the session; 2 min balances freshness and savings.
#   interview  : 3600 s — static content; only changes on redeployment.
TTL_ANALYTICS = 60
TTL_FORECAST = 300
TTL_SEARCH = 120
TTL_INTERVIEW = 3600

# Metric key names stored in Redis
_HITS_KEY = "sl:metrics:hits"
_MISSES_KEY = "sl:metrics:misses"

# Namespace prefix for all cache keys
_NS = "sl:cache:"


class _RedisState:
    """Singleton that holds the shared async Redis pool."""

    client: aioredis.Redis | None = None


_state = _RedisState()


# ── Lifecycle ─────────────────────────────────────────────────────────────────


async def connect_to_redis() -> None:
    """Open a Redis connection pool. Called on application startup."""
    settings = get_settings()
    _state.client = aioredis.from_url(
        settings.redis_url,
        encoding="utf-8",
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        retry_on_timeout=True,
        # Connection pool tuning:
        #   max_connections — caps pool size to avoid exhausting Redis FDs.
        max_connections=20,
    )
    try:
        await _state.client.ping()
        logger.info("Successfully connected to Redis at %s", settings.redis_url)
    except Exception as exc:
        logger.warning("Redis not reachable at startup: %s — caching will retry later.", exc)


async def close_redis_connection() -> None:
    """Close the Redis pool. Called on application shutdown."""
    if _state.client is not None:
        await _state.client.aclose()
        _state.client = None
        logger.info("Redis connection closed.")


def get_redis() -> aioredis.Redis | None:
    """Return the active Redis client, or None if unavailable."""
    return _state.client


# ── Health ────────────────────────────────────────────────────────────────────


async def ping() -> bool:
    """Return True if Redis responds to PING, False otherwise."""
    try:
        if _state.client is None:
            return False
        return await _state.client.ping()
    except Exception:
        return False


# ── Key builder ───────────────────────────────────────────────────────────────


def make_key(prefix: str, payload: Any = None) -> str:
    """
    Build a namespaced, optionally content-addressed cache key.

    For GET endpoints with no body, pass payload=None.
    For POST endpoints, pass the request body dict — it is SHA-256 hashed
    so the key is compact and safe regardless of payload complexity.
    """
    if payload is None:
        return f"{_NS}{prefix}"
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    return f"{_NS}{prefix}:{fingerprint}"


# ── Low-level get / set / delete ──────────────────────────────────────────────


async def get(key: str) -> Any | None:
    """
    Fetch a cached value. Returns the deserialised object or None on miss.
    Increments the global hit/miss counters atomically.
    """
    client = _state.client
    if client is None:
        return None
    try:
        raw = await client.get(key)
        if raw is not None:
            await client.incr(_HITS_KEY)
            return json.loads(raw)
        await client.incr(_MISSES_KEY)
        return None
    except Exception as exc:
        logger.warning("Redis GET error for key %s: %s", key, exc)
        return None


async def set(key: str, value: Any, ttl: int) -> None:
    """
    Store a value under key with a TTL (seconds).
    Value is JSON-serialised — compatible with any Pydantic model dict.
    """
    client = _state.client
    if client is None:
        return
    try:
        await client.set(key, json.dumps(value), ex=ttl)
    except Exception as exc:
        logger.warning("Redis SET error for key %s: %s", key, exc)


async def delete(key: str) -> None:
    """Explicitly evict a single key."""
    client = _state.client
    if client is None:
        return
    try:
        await client.delete(key)
    except Exception as exc:
        logger.warning("Redis DELETE error for key %s: %s", key, exc)


async def delete_pattern(pattern: str) -> int:
    """
    Evict all keys matching a glob pattern.
    Uses SCAN (not KEYS) to avoid blocking Redis on large keyspaces.
    Returns the number of keys deleted.
    """
    client = _state.client
    if client is None:
        return 0
    deleted = 0
    try:
        async for key in client.scan_iter(match=pattern, count=100):
            await client.delete(key)
            deleted += 1
    except Exception as exc:
        logger.warning("Redis SCAN/DELETE error for pattern %s: %s", pattern, exc)
    return deleted


# ── Metrics ───────────────────────────────────────────────────────────────────


async def get_metrics() -> dict:
    """
    Return current cache hit/miss counters and derived hit ratio.
    All reads are O(1) GET operations on the two metric keys.
    """
    client = _state.client
    if client is None:
        return {"hits": 0, "misses": 0, "hit_ratio": 0.0, "redis_connected": False}

    try:
        hits_raw, misses_raw = await client.mget(_HITS_KEY, _MISSES_KEY)
        hits = int(hits_raw or 0)
        misses = int(misses_raw or 0)
        total = hits + misses
        ratio = round(hits / total * 100, 2) if total else 0.0
        return {
            "hits": hits,
            "misses": misses,
            "total_requests": total,
            "hit_ratio": ratio,
            "redis_connected": True,
        }
    except Exception as exc:
        logger.warning("Redis metrics read error: %s", exc)
        return {"hits": 0, "misses": 0, "hit_ratio": 0.0, "redis_connected": False}


async def reset_metrics() -> None:
    """Reset hit/miss counters to zero (useful for testing)."""
    client = _state.client
    if client is None:
        return
    try:
        await client.delete(_HITS_KEY, _MISSES_KEY)
    except Exception as exc:
        logger.warning("Redis metrics reset error: %s", exc)


# ── Invalidation helpers ──────────────────────────────────────────────────────


async def invalidate_analytics() -> int:
    """Evict all analytics cache entries."""
    return await delete_pattern(f"{_NS}analytics:*")


async def invalidate_capacity() -> int:
    """Evict all capacity forecast cache entries."""
    return await delete_pattern(f"{_NS}capacity:*")


async def invalidate_search() -> int:
    """Evict all search query cache entries."""
    return await delete_pattern(f"{_NS}search:*")


async def invalidate_interview() -> int:
    """Evict the interview explanation cache entry."""
    return await delete_pattern(f"{_NS}interview:*")


async def invalidate_all() -> int:
    """Nuclear option — evict every ScaleLens cache key."""
    return await delete_pattern(f"{_NS}*")
