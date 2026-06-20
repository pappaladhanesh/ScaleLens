"""Business logic for the Failure Simulator module.

Manages live cluster objects in an in-process registry (clusters are stateful
and short-lived simulations) and persists each snapshot + recovery report to
MongoDB for auditing. Free of FastAPI imports so it stays testable.
"""

from __future__ import annotations

import random
import uuid
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.cluster import Cluster, NodeStatus
from app.core.cluster_metrics import compute_metrics
from app.schemas.failure import (
    ClusterMetrics,
    ClusterState,
    CreateClusterRequest,
    NodeState,
    RecoveryReport,
    ShardState,
    SimulationResponse,
)

_COLLECTION = "clusters"
_SHARD_SAMPLE = 40

# In-process registry of live clusters keyed by cluster_id.
_CLUSTERS: dict[str, Cluster] = {}


def _snapshot(cluster_id: str, cluster: Cluster) -> ClusterState:
    """Build a serializable snapshot of the current cluster state."""
    primary_counts = {n: 0 for n in cluster.nodes}
    replica_counts = {n: 0 for n in cluster.nodes}
    for shard in cluster.shards.values():
        if shard.placement:
            primary_counts[shard.primary] = primary_counts.get(shard.primary, 0) + 1
            for r in shard.replicas:
                replica_counts[r] = replica_counts.get(r, 0) + 1

    nodes = [
        NodeState(
            name=n.name,
            status=n.status.value,
            primary_shards=primary_counts.get(n.name, 0),
            replica_shards=replica_counts.get(n.name, 0),
        )
        for n in cluster.nodes.values()
    ]
    shard_sample = [
        ShardState(id=s.id, primary=s.primary, replicas=s.replicas)
        for s in list(cluster.shards.values())[:_SHARD_SAMPLE]
    ]
    metrics = ClusterMetrics(**compute_metrics(cluster))
    return ClusterState(
        cluster_id=cluster_id,
        replication_factor=cluster.replication_factor,
        nodes=nodes,
        shard_sample=shard_sample,
        metrics=metrics,
    )


async def create_cluster(db: AsyncIOMotorDatabase, req: CreateClusterRequest) -> ClusterState:
    """Provision a new healthy cluster and persist its initial state."""
    cluster = Cluster(
        node_count=req.node_count,
        shard_count=req.shard_count,
        replication_factor=req.replication_factor,
        vnodes=req.vnodes,
    )
    cluster.initialize()
    cluster_id = uuid.uuid4().hex
    _CLUSTERS[cluster_id] = cluster

    state = _snapshot(cluster_id, cluster)
    await db[_COLLECTION].insert_one(
        {
            "cluster_id": cluster_id,
            "created_at": datetime.now(timezone.utc),
            "config": req.model_dump(),
            "latest_metrics": state.metrics.model_dump(),
        }
    )
    return state


def get_cluster(cluster_id: str) -> Cluster | None:
    return _CLUSTERS.get(cluster_id)


def get_state(cluster_id: str) -> ClusterState | None:
    cluster = _CLUSTERS.get(cluster_id)
    return _snapshot(cluster_id, cluster) if cluster else None


async def _apply(
    db: AsyncIOMotorDatabase,
    cluster_id: str,
    mutate,
) -> SimulationResponse | None:
    """Snapshot before, run ``mutate``, reconcile, snapshot after, persist."""
    cluster = _CLUSTERS.get(cluster_id)
    if cluster is None:
        return None

    before = _snapshot(cluster_id, cluster)
    mutate(cluster)
    report_data = cluster.reconcile()
    after = _snapshot(cluster_id, cluster)
    report = RecoveryReport(**report_data)

    await db[_COLLECTION].update_one(
        {"cluster_id": cluster_id},
        {
            "$set": {"latest_metrics": after.metrics.model_dump()},
            "$push": {
                "history": {
                    "at": datetime.now(timezone.utc),
                    "report": report.model_dump(),
                    "metrics": after.metrics.model_dump(),
                }
            },
        },
    )
    return SimulationResponse(before=before, after=after, report=report)


async def fail_nodes(
    db: AsyncIOMotorDatabase, cluster_id: str, names: list[str], degraded: bool
) -> SimulationResponse | None:
    status = NodeStatus.DEGRADED if degraded else NodeStatus.OFFLINE

    def mutate(cluster: Cluster) -> None:
        for name in names:
            cluster.set_status(name, status)

    return await _apply(db, cluster_id, mutate)


async def fail_random(
    db: AsyncIOMotorDatabase, cluster_id: str, count: int
) -> SimulationResponse | None:
    cluster = _CLUSTERS.get(cluster_id)
    if cluster is None:
        return None
    healthy = [n.name for n in cluster.nodes.values() if n.available]
    chosen = random.sample(healthy, min(count, len(healthy)))
    return await fail_nodes(db, cluster_id, chosen, degraded=False)


async def recover_nodes(
    db: AsyncIOMotorDatabase, cluster_id: str, names: list[str]
) -> SimulationResponse | None:
    def mutate(cluster: Cluster) -> None:
        for name in names:
            cluster.set_status(name, NodeStatus.HEALTHY)

    return await _apply(db, cluster_id, mutate)


async def get_recovery_report(db: AsyncIOMotorDatabase, cluster_id: str) -> RecoveryReport | None:
    """Return the most recent persisted recovery report for a cluster."""
    doc = await db[_COLLECTION].find_one({"cluster_id": cluster_id})
    if not doc:
        return None
    history = doc.get("history") or []
    if not history:
        # No failures simulated yet: return a zeroed report.
        return RecoveryReport(
            shards_moved=0,
            promotions=0,
            shards_at_risk=0,
            shards_lost=0,
            recovery_time_ms=0.0,
        )
    return RecoveryReport(**history[-1]["report"])
