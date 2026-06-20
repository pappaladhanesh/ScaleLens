"""REST endpoints for the Analytics overview."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db import redis_client
from app.db.mongo import get_database
from app.schemas.distribution import AnalyticsOverview
from app.services import distribution_service

router = APIRouter(prefix="/analytics", tags=["analytics"])

# Cache key — static GET with no body, so a plain string key is sufficient.
_CACHE_KEY = redis_client.make_key("analytics:overview")


@router.get("/overview", response_model=AnalyticsOverview)
async def overview(
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> AnalyticsOverview:
    """
    Return aggregated metrics across all persisted simulations.

    Caching strategy:
      - TTL 60 s — analytics aggregate a full MongoDB collection scan, which
        is expensive at scale. Caching trades ≤60 s of staleness for a 100×
        reduction in DB reads.
      - Invalidated explicitly by DELETE /api/cache/invalidate?module=analytics
        so operators can force a refresh after a bulk data import.
    """
    # ── Cache read ─────────────────────────────────────────────────────────
    cached = await redis_client.get(_CACHE_KEY)
    if cached is not None:
        return AnalyticsOverview(**cached)

    # ── Cache miss → origin ────────────────────────────────────────────────
    result = await distribution_service.get_analytics(db)

    # ── Cache write ────────────────────────────────────────────────────────
    await redis_client.set(_CACHE_KEY, result.model_dump(), ttl=redis_client.TTL_ANALYTICS)

    return result
