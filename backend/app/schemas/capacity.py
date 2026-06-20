"""Pydantic models for the Capacity Planner module."""

from __future__ import annotations

from pydantic import BaseModel, Field


class WorkloadInput(BaseModel):
    """User-supplied workload assumptions."""

    dau: int = Field(100_000, ge=1, description="Daily active users.")
    requests_per_user: int = Field(50, ge=1, description="Requests/user/day.")
    avg_payload_kb: float = Field(5.0, gt=0, description="Average payload (KB).")
    monthly_growth_pct: float = Field(10.0, ge=0, le=100)
    replication_factor: int = Field(3, ge=1, le=10)
    retention_days: int = Field(90, ge=1)


class CapacitySnapshot(BaseModel):
    """Computed metrics for a single point in time."""

    month: int
    dau: int
    daily_requests: int
    monthly_requests: int
    peak_rps: float
    daily_data_gb: float
    monthly_storage_growth_gb: float
    stored_gb: float
    required_nodes: int
    required_shards: int
    cluster_utilization_pct: float
    compute_cost: float
    storage_cost: float
    network_cost: float
    total_monthly_cost: float


class ForecastResponse(BaseModel):
    """Forecast id, current snapshot and projections."""

    forecast_id: str
    workload: WorkloadInput
    current: CapacitySnapshot
    projections: list[CapacitySnapshot]  # months 3, 6, 12
    annual_storage_gb: float


class Recommendation(BaseModel):
    action: str
    reason: str
    priority: str  # high | medium | low | info


class RecommendationResponse(BaseModel):
    recommendations: list[Recommendation]


class HistoryItem(BaseModel):
    forecast_id: str
    created_at: str
    dau: int
    total_monthly_cost: float
    required_nodes: int
