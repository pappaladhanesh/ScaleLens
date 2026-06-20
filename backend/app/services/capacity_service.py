"""Business logic for the Capacity Planner module.

Runs forecasts, generates recommendations, persists results to MongoDB, and
exports a stored forecast as a flat dict (consumed by the export endpoint).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.capacity import CapacityConstants, Workload, compute_snapshot, project
from app.core.optimization import recommend
from app.schemas.capacity import (
    CapacitySnapshot,
    ForecastResponse,
    HistoryItem,
    Recommendation,
    RecommendationResponse,
    WorkloadInput,
)

_COLLECTION = "forecasts"
_CONSTANTS = CapacityConstants()
# Projection horizons (months) requested by the spec.
_HORIZONS = [3, 6, 12]


def _to_workload(wl: WorkloadInput) -> Workload:
    return Workload(
        dau=wl.dau,
        requests_per_user=wl.requests_per_user,
        avg_payload_kb=wl.avg_payload_kb,
        monthly_growth_pct=wl.monthly_growth_pct,
        replication_factor=wl.replication_factor,
        retention_days=wl.retention_days,
    )


def _build_forecast(wl: WorkloadInput) -> tuple[dict, list[dict]]:
    """Return (current snapshot, projections) as plain dicts."""
    domain = _to_workload(wl)
    current = compute_snapshot(domain, domain.dau, _CONSTANTS)
    current["month"] = 0
    projections = project(domain, _CONSTANTS, _HORIZONS)
    return current, projections


async def generate_forecast(db: AsyncIOMotorDatabase, wl: WorkloadInput) -> ForecastResponse:
    """Compute a forecast, persist it, and return the response."""
    current, projections = _build_forecast(wl)
    forecast_id = uuid.uuid4().hex
    # Annual storage = stored data at the 12-month projection.
    annual_storage = next(
        (p["stored_gb"] for p in projections if p["month"] == 12),
        current["stored_gb"],
    )

    await db[_COLLECTION].insert_one(
        {
            "forecast_id": forecast_id,
            "created_at": datetime.now(timezone.utc),
            "workload": wl.model_dump(),
            "current": current,
            "projections": projections,
            "annual_storage_gb": annual_storage,
        }
    )

    return ForecastResponse(
        forecast_id=forecast_id,
        workload=wl,
        current=CapacitySnapshot(**current),
        projections=[CapacitySnapshot(**p) for p in projections],
        annual_storage_gb=round(annual_storage, 2),
    )


def generate_recommendations(wl: WorkloadInput) -> RecommendationResponse:
    """Generate scaling recommendations for a workload (no persistence)."""
    current, projections = _build_forecast(wl)
    twelve = next((p for p in projections if p["month"] == 12), current)
    recs = recommend(_to_workload(wl), current, twelve)
    return RecommendationResponse(recommendations=[Recommendation(**r) for r in recs])


async def list_history(db: AsyncIOMotorDatabase, limit: int = 25) -> list[HistoryItem]:
    """Return recent forecasts (most recent first)."""
    cursor = db[_COLLECTION].find({}).sort("created_at", -1).limit(limit)
    items: list[HistoryItem] = []
    async for doc in cursor:
        items.append(
            HistoryItem(
                forecast_id=doc["forecast_id"],
                created_at=doc["created_at"].isoformat(),
                dau=doc["current"]["dau"],
                total_monthly_cost=doc["current"]["total_monthly_cost"],
                required_nodes=doc["current"]["required_nodes"],
            )
        )
    return items


async def export_forecast(db: AsyncIOMotorDatabase, forecast_id: str) -> dict | None:
    """Return a stored forecast as a JSON-serializable dict for export."""
    doc = await db[_COLLECTION].find_one({"forecast_id": forecast_id})
    if not doc:
        return None
    doc.pop("_id", None)
    if isinstance(doc.get("created_at"), datetime):
        doc["created_at"] = doc["created_at"].isoformat()
    return doc
