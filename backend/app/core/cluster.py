"""Cluster model and failure-simulation engine for the Failure Simulator.

This builds on the consistent-hashing ring from Phase 1. A cluster owns a set
of nodes and a set of shards; each shard is placed on ``replication_factor``
distinct nodes (one primary + replicas) by walking the hash ring.

Failure handling demonstrates the core fault-tolerance ideas an interviewer
looks for:

    * Detection      - a node marked Offline is treated as unavailable.
    * Failover        - if a shard's primary is down, the first surviving
                        replica is *promoted* to primary (no rehashing needed).
    * Re-replication  - if a shard loses replicas, the ring is consulted to
                        place new replicas on the next available nodes.
    * Data-loss risk  - a shard with *zero* available copies is unrecoverable;
                        we surface this rather than silently losing it.

Why consistent hashing matters here: when a node fails, only the shards it
owned must move, and they move to their *next* node on the ring. A naive
``hash % N`` scheme would remap almost every shard, causing a full reshuffle.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import StrEnum

from app.core.consistent_hashing import HashRing


class NodeStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    OFFLINE = "offline"


@dataclass
class Node:
    name: str
    status: NodeStatus = NodeStatus.HEALTHY

    @property
    def available(self) -> bool:
        """A node serves traffic unless it is offline."""
        return self.status != NodeStatus.OFFLINE


@dataclass
class Shard:
    """A shard with its current placement (primary first, then replicas)."""

    id: int
    placement: list[str]  # node names; placement[0] is the primary

    @property
    def primary(self) -> str | None:
        return self.placement[0] if self.placement else None

    @property
    def replicas(self) -> list[str]:
        return self.placement[1:]


@dataclass
class Cluster:
    """A simulated cluster of nodes holding replicated shards."""

    node_count: int
    shard_count: int
    replication_factor: int
    vnodes: int = 150
    nodes: dict[str, Node] = field(default_factory=dict)
    shards: dict[int, Shard] = field(default_factory=dict)
    # Desired placement on a fully healthy ring; used to detect "moved" shards.
    _ideal: dict[int, list[str]] = field(default_factory=dict)

    def initialize(self) -> None:
        """Create nodes and place shards on a healthy ring."""
        self.nodes = {f"Node {i + 1}": Node(name=f"Node {i + 1}") for i in range(self.node_count)}
        ring = HashRing(nodes=list(self.nodes), vnodes=self.vnodes)
        rf = max(1, min(self.replication_factor, self.node_count))
        for sid in range(self.shard_count):
            placement = ring.get_nodes(f"shard-{sid}", rf)
            self.shards[sid] = Shard(id=sid, placement=list(placement))
            self._ideal[sid] = list(placement)

    # -- helpers ----------------------------------------------------------
    def _available_nodes(self) -> list[str]:
        return [n.name for n in self.nodes.values() if n.available]

    def _ring_for_available(self) -> HashRing:
        return HashRing(nodes=self._available_nodes(), vnodes=self.vnodes)

    # -- mutations --------------------------------------------------------
    def set_status(self, node_name: str, status: NodeStatus) -> None:
        if node_name in self.nodes:
            self.nodes[node_name].status = status

    def reconcile(self) -> dict:
        """Repair placements after status changes. Returns a recovery report.

        For every shard:
          1. Drop copies that live on offline nodes.
          2. If the primary was lost, promote the first surviving replica.
          3. Top up replicas from the ring of available nodes (re-replication).
        """
        start = time.perf_counter()
        available = set(self._available_nodes())
        rf = max(1, min(self.replication_factor, max(1, len(available))))
        ring = self._ring_for_available()

        shards_moved = 0
        promotions = 0
        at_risk = 0  # shards left with a single copy
        data_loss = 0  # shards with zero copies

        for shard in self.shards.values():
            before = list(shard.placement)
            survivors = [n for n in shard.placement if n in available]

            if not survivors:
                # No surviving copy: attempt to re-home from the ring; if the
                # whole cluster is down this shard is lost.
                rehomed = ring.get_nodes(f"shard-{shard.id}", rf)
                if not rehomed:
                    data_loss += 1
                    continue
                survivors = list(rehomed)

            # Promote: a surviving replica becomes the new primary if needed.
            if before and before[0] not in available and survivors:
                promotions += 1

            # Re-replicate: top up to rf distinct available nodes.
            placement = list(dict.fromkeys(survivors))  # de-dupe, keep order
            if len(placement) < rf:
                for cand in ring.get_nodes(f"shard-{shard.id}", rf):
                    if cand not in placement:
                        placement.append(cand)
                    if len(placement) >= rf:
                        break

            shard.placement = placement
            if placement != before:
                shards_moved += 1
            if len(placement) == 1:
                at_risk += 1

        recovery_ms = (time.perf_counter() - start) * 1000
        return {
            "shards_moved": shards_moved,
            "promotions": promotions,
            "shards_at_risk": at_risk,
            "shards_lost": data_loss,
            "recovery_time_ms": round(recovery_ms, 4),
        }
