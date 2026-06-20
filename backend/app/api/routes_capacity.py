"""REST endpoints for the Capacity Planner module."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.metrics import (
    CAPACITY_FORECAST_DURATION_SECONDS,
    CAPACITY_FORECASTS_TOTAL,
)
from app.db import redis_client
from app.db.mongo import get_database
from app.schemas.capacity import (
    ForecastResponse,
    HistoryItem,
    RecommendationResponse,
    WorkloadInput,
)
from app.services import capacity_service

router = APIRouter(prefix="/capacity", tags=["capacity"])


@router.post("/forecast", response_model=ForecastResponse)
async def forecast(
    wl: WorkloadInput,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ForecastResponse:
    """
    Generate and persist a capacity forecast.

    Instrumentation:
      - CAPACITY_FORECAST_DURATION_SECONDS: measures the projection loop +
        MongoDB write time. Cache hits bypass this — only real computation
        is timed, giving accurate percentile data in Grafana.
      - CAPACITY_FORECASTS_TOTAL: incremented on every call (including
        cache hits) to track total forecast request volume.

    Caching:
      - Content-addressed key (SHA-256 of WorkloadInput body).
      - TTL 300 s. Cross-invalidates analytics cache on write.
    """
    CAPACITY_FORECASTS_TOTAL.inc()

    cache_key = redis_client.make_key("capacity:forecast", wl.model_dump())

    # ── Cache read ─────────────────────────────────────────────────────────
    cached = await redis_client.get(cache_key)
    if cached is not None:
        return ForecastResponse(**cached)

    # ── Cache miss → origin (timed) ───────────────────────────────────────
    t0 = time.perf_counter()
    result = await capacity_service.generate_forecast(db, wl)
    CAPACITY_FORECAST_DURATION_SECONDS.observe(time.perf_counter() - t0)

    # ── Cache write + cross-invalidation ──────────────────────────────────
    await redis_client.set(cache_key, result.model_dump(), ttl=redis_client.TTL_FORECAST)
    await redis_client.invalidate_analytics()

    return result


@router.post("/recommend", response_model=RecommendationResponse)
async def recommend(wl: WorkloadInput) -> RecommendationResponse:
    """Generate scaling recommendations (fast, uncached)."""
    return capacity_service.generate_recommendations(wl)


@router.get("/history", response_model=list[HistoryItem])
async def history(
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[HistoryItem]:
    """Retrieve recent historical forecasts (live view, uncached)."""
    return await capacity_service.list_history(db)


@router.get("/export/{forecast_id}", deprecated=True)
async def export(
    forecast_id: str,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    """
    DEPRECATED: This endpoint is currently unused by the frontend.
    Export a stored forecast as JSON.
    """
    result = await capacity_service.export_forecast(db, forecast_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Forecast not found.")
    return result
