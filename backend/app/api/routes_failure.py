"""REST endpoints for the Failure Simulator module."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.metrics import (
    FAILURE_SIM_DURATION_SECONDS,
    FAILURE_SIMS_TOTAL,
)
from app.db.mongo import get_database
from app.schemas.failure import (
    ClusterMetrics,
    ClusterState,
    CreateClusterRequest,
    FailureRequest,
    RandomFailureRequest,
    RecoverRequest,
    RecoveryReport,
    SimulationResponse,
)
from app.services import failure_service

router = APIRouter(prefix="/failure", tags=["failure"])


def _require(result, detail: str = "Cluster not found."):
    if result is None:
        raise HTTPException(status_code=404, detail=detail)
    return result


@router.post("/cluster", response_model=ClusterState)
async def create_cluster(
    req: CreateClusterRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> ClusterState:
    """Provision a new healthy cluster."""
    return await failure_service.create_cluster(db, req)


@router.get("/cluster/{cluster_id}/metrics", response_model=ClusterMetrics, deprecated=True)
async def metrics(cluster_id: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    """
    DEPRECATED: This endpoint is currently unused by the frontend.
    Retrieve metrics for an active cluster.
    """
    state = _require(failure_service.get_state(cluster_id))
    return state.metrics


@router.post("/simulate", response_model=SimulationResponse)
async def simulate_failure(
    req: FailureRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SimulationResponse:
    """
    Fail (or degrade) one or more named nodes and reconcile.

    Instrumentation:
      - FAILURE_SIM_DURATION_SECONDS: measures the consistent-hash ring
        recalculation + shard rebalancing time, which scales with cluster
        size and is interesting to plot.
      - FAILURE_SIMS_TOTAL: total simulation volume for throughput panels.
    """
    FAILURE_SIMS_TOTAL.inc()
    t0 = time.perf_counter()
    result = _require(
        await failure_service.fail_nodes(db, req.cluster_id, req.node_names, req.degraded)
    )
    FAILURE_SIM_DURATION_SECONDS.observe(time.perf_counter() - t0)
    return result


@router.post("/simulate/random", response_model=SimulationResponse)
async def simulate_random_failure(
    req: RandomFailureRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SimulationResponse:
    """Fail a number of randomly selected healthy nodes."""
    FAILURE_SIMS_TOTAL.inc()
    t0 = time.perf_counter()
    result = _require(await failure_service.fail_random(db, req.cluster_id, req.count))
    FAILURE_SIM_DURATION_SECONDS.observe(time.perf_counter() - t0)
    return result


@router.post("/recover", response_model=SimulationResponse)
async def recover(
    req: RecoverRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> SimulationResponse:
    """Bring one or more nodes back to healthy and reconcile."""
    return _require(await failure_service.recover_nodes(db, req.cluster_id, req.node_names))


@router.get("/cluster/{cluster_id}/report", response_model=RecoveryReport, deprecated=True)
async def report(cluster_id: str, db: AsyncIOMotorDatabase = Depends(get_database)):
    """
    DEPRECATED: This endpoint is currently unused by the frontend.
    Generate a full failure-recovery report.
    """
    return _require(await failure_service.get_recovery_report(db, cluster_id))
