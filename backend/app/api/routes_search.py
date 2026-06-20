"""REST endpoints for the Search Engine module."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.metrics import (
    SEARCH_INDEX_BUILD_DURATION_SECONDS,
    SEARCH_QUERIES_TOTAL,
    SEARCH_QUERY_DURATION_SECONDS,
)
from app.db import redis_client
from app.db.mongo import get_database
from app.schemas.search import (
    IndexBuildRequest,
    IndexBuildResponse,
    SearchComparisonResponse,
    SearchRequest,
)
from app.services import search_service

router = APIRouter(prefix="/search", tags=["search"])


@router.post("/index", response_model=IndexBuildResponse)
async def build_index(
    req: IndexBuildRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> IndexBuildResponse:
    """
    Build an inverted index over uploaded or synthetic documents.

    Instrumentation:
      - SEARCH_INDEX_BUILD_DURATION_SECONDS: measures the full build time
        including tokenisation, posting-list construction, and MongoDB write.
      - On completion, invalidates the search cache so stale query results
        from the previous index are evicted.
    """
    t0 = time.perf_counter()
    result = await search_service.build_index(db, req)
    SEARCH_INDEX_BUILD_DURATION_SECONDS.observe(time.perf_counter() - t0)

    # New index → old query results for the same index_id are stale.
    await redis_client.invalidate_search()

    return result


@router.post("/query", response_model=SearchComparisonResponse)
async def query(
    req: SearchRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SearchComparisonResponse:
    """
    Run indexed vs full-scan search and return a comparison.

    Instrumentation:
      - SEARCH_QUERY_DURATION_SECONDS: measures origin computation time
        only on cache misses. Cache hits are excluded (they appear in HTTP
        latency histograms as sub-ms responses).
      - SEARCH_QUERIES_TOTAL: tracks total query volume regardless of
        cache hit/miss, useful for throughput panels.

    Caching strategy:
      - Content-addressed key: hashes the full request body.
      - TTL 120 s: 2 minutes gives good reuse without excessive staleness.
    """
    SEARCH_QUERIES_TOTAL.inc()

    cache_key = redis_client.make_key("search:query", req.model_dump())

    # ── Cache read ─────────────────────────────────────────────────────────
    cached = await redis_client.get(cache_key)
    if cached is not None:
        return SearchComparisonResponse(**cached)

    # ── Cache miss → origin (timed) ───────────────────────────────────────
    t0 = time.perf_counter()
    result = await search_service.search(db, req)
    SEARCH_QUERY_DURATION_SECONDS.observe(time.perf_counter() - t0)

    if result is None:
        raise HTTPException(status_code=404, detail="Index not found.")

    # ── Cache write ────────────────────────────────────────────────────────
    await redis_client.set(cache_key, result.model_dump(), ttl=redis_client.TTL_SEARCH)

    return result
