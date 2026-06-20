"""
routes_benchmarks.py
REST endpoints for the Performance Benchmark module.

Endpoints:
  POST /api/benchmarks/store   — called by Locust's on_test_stop hook
  GET  /api/benchmarks/latest  — called by the frontend dashboard
  GET  /api/benchmarks/history — returns the last N runs for trend charts
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.mongo import get_database
from app.services import benchmark_service

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


@router.post("/store", summary="Store a Locust benchmark result")
async def store_benchmark(
    payload: dict,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    """
    Receive and persist a benchmark result from Locust's on_test_stop hook.

    The payload is the raw aggregated stats dict sent by the locustfile.
    The service layer enriches it with scaling recommendations before
    writing to MongoDB.

    Why accept a raw dict (not a Pydantic model):
      Locust runs evolve over time — new fields get added. Using a free-form
      dict lets the frontend grow without coordinated schema migrations.
      The benchmark collection is append-only, so there is no update path.
    """
    return await benchmark_service.store_result(db, payload)


@router.get("/latest", summary="Latest benchmark result with trend data")
async def latest_benchmark(
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> dict:
    """
    Return the most recent benchmark run plus trend deltas vs the previous run.

    Response includes:
      - has_data:             whether any runs exist
      - latest:               full benchmark result with recommendations
      - trend_vs_previous:    % change in key metrics since the last run
      - history_count:        total number of stored runs
    """
    return await benchmark_service.get_summary(db)


@router.get("/history", summary="Last N benchmark runs")
async def benchmark_history(
    limit: int = Query(default=10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> list[dict]:
    """
    Return the last `limit` benchmark runs in reverse-chronological order.

    Useful for the frontend trend chart. Each entry contains the full
    stats payload including per_endpoint breakdown and recommendations.
    """
    return await benchmark_service.list_latest(db, limit=limit)
