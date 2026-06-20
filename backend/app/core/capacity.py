"""Capacity-planning engine for the Capacity Planner module.

Given a workload (DAU, requests/user, payload, growth, replication, retention)
this computes traffic, storage, infrastructure and cost estimates, then projects
them forward using compound monthly growth.

All constants live in ``CapacityConstants`` so the assumptions are explicit and
easy to discuss in an interview ("what if peak is 15x average instead of 10x?").
The formulas are intentionally first-principles rather than vendor-specific.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

_KB = 1024
_GB = 1024**2  # in KB
_SECONDS_PER_DAY = 86_400


@dataclass(frozen=True)
class CapacityConstants:
    """Tunable planning assumptions."""

    # Peak traffic multiplier over the daily average (diurnal burstiness).
    peak_factor: float = 10.0
    # Sustained requests per second a single node can serve.
    rps_per_node: float = 5_000.0
    # Usable storage per node before adding capacity (GB).
    storage_per_node_gb: float = 2_000.0
    # Target utilisation headroom (don't plan beyond this fraction).
    target_utilization: float = 0.7
    # Shard sizing target (GB per shard).
    gb_per_shard: float = 256.0
    # Cost model (USD).
    cost_per_node_month: float = 350.0
    cost_per_gb_month: float = 0.023
    cost_per_gb_egress: float = 0.08


@dataclass
class Workload:
    """User-supplied workload assumptions."""

    dau: int
    requests_per_user: int
    avg_payload_kb: float
    monthly_growth_pct: float
    replication_factor: int
    retention_days: int


def _ceil_div(value: float, by: float) -> int:
    return int(math.ceil(value / by)) if by > 0 else 0


def compute_snapshot(wl: Workload, dau: int, c: CapacityConstants) -> dict:
    """Compute a full set of metrics for a given DAU (one point in time)."""
    # --- Traffic ---
    daily_requests = dau * wl.requests_per_user
    monthly_requests = daily_requests * 30
    avg_rps = daily_requests / _SECONDS_PER_DAY
    peak_rps = avg_rps * c.peak_factor

    # --- Storage ---
    # New data per day (GB), before replication.
    daily_data_gb = (daily_requests * wl.avg_payload_kb) / _GB
    # Retained dataset = data generated over the retention window, replicated.
    base_dataset_gb = daily_data_gb * wl.retention_days
    stored_gb = base_dataset_gb * wl.replication_factor
    monthly_growth_gb = daily_data_gb * 30 * wl.replication_factor

    # --- Infrastructure ---
    # Nodes must satisfy both throughput and storage, with utilisation headroom.
    nodes_for_rps = _ceil_div(peak_rps, c.rps_per_node * c.target_utilization)
    nodes_for_storage = _ceil_div(stored_gb, c.storage_per_node_gb * c.target_utilization)
    required_nodes = max(1, nodes_for_rps, nodes_for_storage)
    required_shards = max(1, _ceil_div(stored_gb, c.gb_per_shard))

    capacity_rps = required_nodes * c.rps_per_node
    capacity_storage = required_nodes * c.storage_per_node_gb
    util_rps = (peak_rps / capacity_rps * 100) if capacity_rps else 0.0
    util_storage = (stored_gb / capacity_storage * 100) if capacity_storage else 0.0
    cluster_utilization = max(util_rps, util_storage)

    # --- Cost ---
    compute_cost = required_nodes * c.cost_per_node_month
    storage_cost = stored_gb * c.cost_per_gb_month
    # Egress approximated as the response payload served per month.
    network_cost = (monthly_requests * wl.avg_payload_kb / _GB) * c.cost_per_gb_egress
    total_cost = compute_cost + storage_cost + network_cost

    return {
        "dau": dau,
        "daily_requests": int(daily_requests),
        "monthly_requests": int(monthly_requests),
        "peak_rps": round(peak_rps, 2),
        "daily_data_gb": round(daily_data_gb, 3),
        "monthly_storage_growth_gb": round(monthly_growth_gb, 2),
        "stored_gb": round(stored_gb, 2),
        "required_nodes": required_nodes,
        "required_shards": required_shards,
        "cluster_utilization_pct": round(cluster_utilization, 2),
        "compute_cost": round(compute_cost, 2),
        "storage_cost": round(storage_cost, 2),
        "network_cost": round(network_cost, 2),
        "total_monthly_cost": round(total_cost, 2),
    }


def project(wl: Workload, c: CapacityConstants, months: list[int]) -> list[dict]:
    """Project metrics at each requested month using compound growth.

    DAU at month m = DAU0 * (1 + growth) ** m. Annual storage projection is
    derived from the 12-month snapshot.
    """
    g = wl.monthly_growth_pct / 100.0
    out = []
    for m in months:
        dau_m = int(round(wl.dau * ((1 + g) ** m)))
        snap = compute_snapshot(wl, dau_m, c)
        snap["month"] = m
        out.append(snap)
    return out
