"""Scaling optimization engine for the Capacity Planner.

Inspects a projected workload and emits actionable recommendations. Each rule is
intentionally simple and explainable so it can be justified in an interview.
"""

from __future__ import annotations

from app.core.capacity import Workload


def recommend(wl: Workload, current: dict, projected_12m: dict) -> list[dict]:
    """Return a list of {action, reason, priority} recommendations."""
    recs: list[dict] = []

    # Utilisation pressure -> add shards / rebalance.
    if projected_12m["cluster_utilization_pct"] > 75:
        recs.append(
            {
                "action": "Add shards",
                "reason": (
                    "Projected 12-month utilisation is "
                    f"{projected_12m['cluster_utilization_pct']}%. Adding shards "
                    "spreads load and storage across more nodes before saturation."
                ),
                "priority": "high",
            }
        )
        recs.append(
            {
                "action": "Rebalance nodes",
                "reason": (
                    "Redistribute hot shards so no single node becomes a "
                    "throughput or storage bottleneck."
                ),
                "priority": "medium",
            }
        )

    # Node growth -> read replicas to absorb read traffic.
    if projected_12m["required_nodes"] >= current["required_nodes"] * 2:
        recs.append(
            {
                "action": "Add read replicas",
                "reason": (
                    "Node count more than doubles within a year. Read replicas "
                    "offload read-heavy traffic from primaries and improve tail "
                    "latency."
                ),
                "priority": "medium",
            }
        )

    # High request volume -> caching cuts backend load and cost.
    if current["peak_rps"] > 2_000:
        recs.append(
            {
                "action": "Introduce caching",
                "reason": (
                    "Peak RPS is high. A cache layer absorbs repeated reads, "
                    "reducing required nodes and total monthly cost."
                ),
                "priority": "high",
            }
        )

    # Durability -> increase replication when single-copy risk is unacceptable.
    if wl.replication_factor < 3:
        recs.append(
            {
                "action": "Increase replication",
                "reason": (
                    f"Replication factor is {wl.replication_factor}. Increasing to "
                    "3 improves durability and availability during node failures, "
                    "at the cost of additional storage."
                ),
                "priority": "low" if wl.replication_factor == 2 else "high",
            }
        )

    if not recs:
        recs.append(
            {
                "action": "Maintain current architecture",
                "reason": "Projected utilisation and cost remain within healthy "
                "headroom for the planning horizon.",
                "priority": "info",
            }
        )
    return recs
