"""Consistent hashing ring used by the Data Distribution module.

Consistent hashing maps both nodes and record keys onto the same circular
hash space (0 .. 2**32). Each record is owned by the first node found when
walking clockwise from the record's hash position. Replicas are placed on the
next distinct nodes around the ring.

Virtual nodes (a.k.a. ``vnodes``) are used so that each physical node occupies
many positions on the ring. This smooths out the distribution and avoids the
hot-spotting that a naive ``hash(key) % N`` scheme produces when nodes are
added or removed.
"""

from __future__ import annotations

import bisect
import hashlib
from dataclasses import dataclass, field

_RING_SIZE = 2**32


def _hash(key: str) -> int:
    """Stable 32-bit hash of ``key`` derived from MD5.

    MD5 is used purely as a fast, well-distributed hash (not for security).
    """
    digest = hashlib.md5(key.encode("utf-8")).hexdigest()
    return int(digest, 16) % _RING_SIZE


@dataclass
class HashRing:
    """A consistent-hashing ring with configurable virtual nodes."""

    nodes: list[str]
    vnodes: int = 150
    # Sorted list of (position_on_ring, node_name).
    _ring: list[tuple[int, str]] = field(default_factory=list, init=False)
    _positions: list[int] = field(default_factory=list, init=False)

    def __post_init__(self) -> None:
        self._build()

    def _build(self) -> None:
        """Populate the ring with ``vnodes`` positions per physical node."""
        ring: list[tuple[int, str]] = []
        for node in self.nodes:
            for v in range(self.vnodes):
                ring.append((_hash(f"{node}#{v}"), node))
        ring.sort(key=lambda item: item[0])
        self._ring = ring
        self._positions = [pos for pos, _ in ring]

    def get_nodes(self, key: str, replicas: int) -> list[str]:
        """Return the owning node plus ``replicas - 1`` distinct replica nodes.

        Walks clockwise from the key's hash position, collecting distinct
        physical nodes until ``replicas`` are found or all nodes are used.
        """
        if not self._ring:
            return []

        replicas = max(1, min(replicas, len(self.nodes)))
        start = bisect.bisect(self._positions, _hash(key)) % len(self._ring)

        result: list[str] = []
        seen: set[str] = set()
        for i in range(len(self._ring)):
            _, node = self._ring[(start + i) % len(self._ring)]
            if node not in seen:
                seen.add(node)
                result.append(node)
                if len(result) == replicas:
                    break
        return result
