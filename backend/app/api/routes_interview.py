"""
routes_interview.py
FastAPI router for the Interview Mode feature.

Exposes GET /api/interview/explanation which returns a structured,
system-design-interview-grade explanation of the ScaleLens architecture.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.db import redis_client
from app.services import interview_service

router = APIRouter(prefix="/interview", tags=["interview"])

# Static GET — plain key, no content-addressing needed.
_CACHE_KEY = redis_client.make_key("interview:explanation")


@router.get(
    "/explanation",
    summary="Architecture Explanation",
    description=(
        "Returns a structured system-design interview answer covering "
        "Consistent Hashing, Virtual Nodes, Replication, Sharding, "
        "Search Engine Design, Failure Recovery, Capacity Planning, "
        "and system trade-offs."
    ),
)
async def get_explanation() -> dict:
    """
    Return the full Interview Mode architecture explanation.

    Caching strategy:
      - TTL 3600 s (1 hour) — this content is purely static; it changes
        only when the service is redeployed. Long TTL maximises cache
        efficiency.
      - Invalidate manually via DELETE /api/cache/invalidate?module=interview
        after a content update without restarting the server.
    """
    # ── Cache read ─────────────────────────────────────────────────────────
    cached = await redis_client.get(_CACHE_KEY)
    if cached is not None:
        return cached

    # ── Cache miss → origin ────────────────────────────────────────────────
    result = interview_service.get_architecture_explanation()

    # ── Cache write ────────────────────────────────────────────────────────
    await redis_client.set(_CACHE_KEY, result, ttl=redis_client.TTL_INTERVIEW)

    return result
