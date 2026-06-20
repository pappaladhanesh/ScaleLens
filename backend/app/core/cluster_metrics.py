"""Cluster metric calculations for the Failure Simulator.

Kept separate from the cluster mutation logic so the formulas are easy to read
and reason about in an interview setting.
"""

from __future__ import annotations

from app.core.cluster import Cluster, NodeStatus


def compute_metrics(cluster: Cluster) -> dict:
    """Compute availability and capacity metrics for the current state."""
    total = len(cluster.nodes)
    active = sum(1 for n in cluster.nodes.values() if n.available)
    failed = total - active
    degraded = sum(1 for n in cluster.nodes.values() if n.status == NodeStatus.DEGRADED)

    # Availability: fraction of nodes able to serve traffic. Degraded nodes
    # still serve but at reduced capacity, so they count as half.
    serving = active - 0.5 * degraded
    availability = (serving / total * 100) if total else 0.0

    # Replication coverage: fraction of shards that still hold >= 2 copies
    # (i.e. can survive one more failure without data-loss risk).
    covered = sum(1 for s in cluster.shards.values() if len(s.placement) >= 2)
    total_shards = len(cluster.shards) or 1
    replication_coverage = covered / total_shards * 100

    # Data-loss risk: shards down to a single copy or none.
    at_risk = sum(1 for s in cluster.shards.values() if len(s.placement) <= 1)
    data_loss_risk = at_risk / total_shards * 100

    # Throughput impact: lost serving capacity relative to a healthy cluster.
    throughput_impact = ((total - serving) / total * 100) if total else 0.0

    return {
        "total_nodes": total,
        "active_nodes": active,
        "failed_nodes": failed,
        "degraded_nodes": degraded,
        "availability_pct": round(availability, 2),
        "replication_coverage_pct": round(replication_coverage, 2),
        "data_loss_risk_pct": round(data_loss_risk, 2),
        "throughput_impact_pct": round(throughput_impact, 2),
    }
