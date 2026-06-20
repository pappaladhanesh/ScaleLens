"""Business logic for the Data Distribution module.

Kept independent of FastAPI so it can be unit-tested and reused. Persists each
simulation to MongoDB and computes the analytics overview.
"""

from __future__ import annotations

from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.consistent_hashing import HashRing
from app.schemas.distribution import (
    AnalyticsOverview,
    DistributionRequest,
    DistributionResponse,
    NodeStats,
    ShardMapEntry,
)

_COLLECTION = "simulations"
_SHARD_SAMPLE_SIZE = 50


def _node_names(count: int) -> list[str]:
    return [f"Node {i + 1}" for i in range(count)]


def _record_keys(req: DistributionRequest) -> list[str]:
    """Use provided keys (CSV) or generate synthetic ones."""
    if req.record_keys:
        return req.record_keys
    return [f"record-{i}" for i in range(req.record_count)]


def run_distribution(req: DistributionRequest) -> DistributionResponse:
    """Distribute records across nodes using consistent hashing.

    Storage math:
        StoragePerNode      = TotalData / NumberOfNodes
        ReplicationStorage  = StoragePerNode * ReplicationFactor
    """
    nodes = _node_names(req.node_count)
    keys = _record_keys(req)
    ring = HashRing(nodes=nodes, vnodes=req.vnodes)

    primary_counts = {n: 0 for n in nodes}
    total_counts = {n: 0 for n in nodes}
    shard_sample: list[ShardMapEntry] = []

    for idx, key in enumerate(keys):
        placement = ring.get_nodes(key, req.replication_factor)
        if not placement:
            continue
        primary, replicas = placement[0], placement[1:]
        primary_counts[primary] += 1
        for n in placement:
            total_counts[n] += 1
        if idx < _SHARD_SAMPLE_SIZE:
            shard_sample.append(ShardMapEntry(key=key, primary=primary, replicas=replicas))

    record_count = len(keys)
    total_data_bytes = record_count * req.avg_record_bytes
    storage_per_node = total_data_bytes / req.node_count if req.node_count else 0.0
    replication_storage = int(storage_per_node * req.replication_factor)
    max_total = max(total_counts.values()) if total_counts else 0

    node_stats: list[NodeStats] = []
    for n in nodes:
        load = (total_counts[n] / max_total * 100) if max_total else 0.0
        node_stats.append(
            NodeStats(
                node=n,
                primary_records=primary_counts[n],
                total_records=total_counts[n],
                storage_bytes=total_counts[n] * req.avg_record_bytes,
                load_percentage=round(load, 2),
            )
        )

    return DistributionResponse(
        node_count=req.node_count,
        replication_factor=req.replication_factor,
        record_count=record_count,
        total_data_bytes=total_data_bytes,
        replication_storage_bytes=replication_storage,
        storage_per_node_bytes=round(storage_per_node, 2),
        nodes=node_stats,
        shard_map_sample=shard_sample,
    )


async def save_simulation(
    db: AsyncIOMotorDatabase, result: DistributionResponse
) -> DistributionResponse:
    """Persist a simulation result and return it with id + timestamp."""
    doc = result.model_dump(exclude={"id"})
    doc["created_at"] = datetime.now(timezone.utc)
    inserted = await db[_COLLECTION].insert_one(doc)
    result.id = str(inserted.inserted_id)
    result.created_at = doc["created_at"]
    return result


async def get_analytics(db: AsyncIOMotorDatabase) -> AnalyticsOverview:
    """Aggregate metrics across all persisted simulations using MongoDB."""
    pipeline = [
        {
            "$project": {
                "node_count": {"$ifNull": ["$node_count", 0]},
                "record_count": {"$ifNull": ["$record_count", 0]},
                "replication_factor": {"$ifNull": ["$replication_factor", 1]},
                "avg_load": {
                    "$cond": {
                        "if": {"$and": [{"$isArray": "$nodes"}, {"$gt": [{"$size": "$nodes"}, 0]}]},
                        "then": {"$avg": "$nodes.load_percentage"},
                        "else": 0,
                    }
                },
            }
        },
        {
            "$group": {
                "_id": None,
                "total_sims": {"$sum": 1},
                "total_nodes": {"$sum": "$node_count"},
                "total_records": {"$sum": "$record_count"},
                "avg_utilization": {"$avg": "$avg_load"},
                "avg_overhead_raw": {"$avg": {"$subtract": ["$replication_factor", 1]}},
            }
        },
    ]

    cursor = db[_COLLECTION].aggregate(pipeline)
    result = None
    async for doc in cursor:
        result = doc
        break

    if not result:
        return AnalyticsOverview(
            total_simulations=0,
            total_nodes=0,
            total_records=0,
            average_storage_utilization=0.0,
            replication_overhead_percentage=0.0,
        )

    return AnalyticsOverview(
        total_simulations=result.get("total_sims", 0),
        total_nodes=result.get("total_nodes", 0),
        total_records=result.get("total_records", 0),
        average_storage_utilization=round(result.get("avg_utilization", 0) or 0.0, 2),
        replication_overhead_percentage=round((result.get("avg_overhead_raw", 0) or 0.0) * 100, 2),
    )
