"""Pydantic models for the Failure Simulator module."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CreateClusterRequest(BaseModel):
    """Inputs for provisioning a simulated cluster."""

    node_count: int = Field(6, ge=1, le=100)
    shard_count: int = Field(60, ge=1, le=100_000)
    replication_factor: int = Field(3, ge=1, le=10)
    vnodes: int = Field(150, ge=1, le=1000)


class NodeState(BaseModel):
    name: str
    status: str  # healthy | degraded | offline
    primary_shards: int
    replica_shards: int


class ShardState(BaseModel):
    id: int
    primary: str
    replicas: list[str]


class ClusterMetrics(BaseModel):
    total_nodes: int
    active_nodes: int
    failed_nodes: int
    degraded_nodes: int
    availability_pct: float
    replication_coverage_pct: float
    data_loss_risk_pct: float
    throughput_impact_pct: float


class ClusterState(BaseModel):
    """Full snapshot of a cluster: id, nodes, shard sample and metrics."""

    cluster_id: str
    replication_factor: int
    nodes: list[NodeState]
    shard_sample: list[ShardState]
    metrics: ClusterMetrics


class FailureRequest(BaseModel):
    """Mark one or more nodes offline (or degraded)."""

    cluster_id: str
    node_names: list[str] = Field(default_factory=list)
    degraded: bool = Field(False, description="Mark nodes as degraded instead of fully offline.")


class RandomFailureRequest(BaseModel):
    """Fail a number of randomly selected nodes."""

    cluster_id: str
    count: int = Field(1, ge=1, le=100)


class RecoverRequest(BaseModel):
    """Bring one or more nodes back to healthy."""

    cluster_id: str
    node_names: list[str] = Field(default_factory=list)


class RecoveryReport(BaseModel):
    """Outcome of a reconcile pass after a state change."""

    shards_moved: int
    promotions: int
    shards_at_risk: int
    shards_lost: int
    recovery_time_ms: float


class SimulationResponse(BaseModel):
    """Before/after snapshot plus the recovery report for one action."""

    before: ClusterState
    after: ClusterState
    report: RecoveryReport
