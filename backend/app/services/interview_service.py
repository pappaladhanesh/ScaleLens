"""
interview_service.py
Service layer for the Interview Mode feature.

Generates a structured, system-design-interview-grade explanation of the
ScaleLens distributed architecture. Each section reads exactly like a
well-rehearsed senior engineering answer — covering motivation, trade-offs,
and alternatives considered.
"""

from __future__ import annotations


def get_architecture_explanation() -> dict:
    """Return the full architecture explanation payload."""
    return {
        "title": "ScaleLens Architecture",
        "subtitle": (
            "A senior engineer's walkthrough of every design decision in the "
            "ScaleLens distributed search and capacity-planning platform."
        ),
        "sections": [
            {
                "heading": "Architecture Overview",
                "icon": "🏗",
                "content": (
                    "ScaleLens is a horizontally-scalable, distributed search and "
                    "capacity-planning platform. Requests arrive at a stateless "
                    "FastAPI gateway that enforces authentication, rate-limiting, "
                    "and request routing. Documents are partitioned across a ring of "
                    "storage nodes using Consistent Hashing, with each shard "
                    "replicated across multiple nodes for fault tolerance. A "
                    "scatter-gather query fan-out pattern is used for full-text "
                    "search, and a time-series forecasting layer projects future "
                    "infrastructure needs. MongoDB persists simulation state and "
                    "historical capacity data. The entire stack is containerised "
                    "with Docker and wired together via Docker Compose."
                ),
            },
            {
                "heading": "Consistent Hashing",
                "icon": "🔄",
                "content": (
                    "We chose Consistent Hashing as the data-partitioning strategy "
                    "over naive modulo hashing (key % N) for one critical reason: "
                    "operational stability during topology changes. With modulo "
                    "hashing, adding or removing even a single node requires "
                    "remapping and migrating almost all keys across the cluster — an "
                    "O(N) disruption that causes massive rebalancing traffic and "
                    "temporary unavailability. Consistent Hashing maps both nodes "
                    "and keys onto a circular hash space (the 'ring'). Each key is "
                    "owned by the first node encountered moving clockwise. When a "
                    "node joins or leaves, only the keys in its immediate clockwise "
                    "segment need to move — on average 1/N of the total dataset. "
                    "This makes scale-out and node recovery operations nearly "
                    "transparent to clients. Alternatives considered: Range-based "
                    "sharding (simple but creates hotspots) and directory-based "
                    "sharding (flexible but adds a single point of failure)."
                ),
            },
            {
                "heading": "Virtual Nodes",
                "icon": "⚡",
                "content": (
                    "A naive consistent hash ring with one token per physical node "
                    "suffers from non-uniform load distribution — by pure probability, "
                    "some nodes end up owning much larger arc segments than others. "
                    "Virtual Nodes (vNodes) fix this by assigning each physical node "
                    "multiple positions (tokens) on the ring, typically 100–200 per "
                    "node. The resulting arc segments are small and numerous, and "
                    "their aggregate coverage per physical node converges to roughly "
                    "equal shares. This produces three benefits: (1) uniform storage "
                    "utilisation across nodes, (2) fine-grained load balancing during "
                    "failures — load is spread across many neighbours rather than "
                    "collapsing onto one, and (3) simpler heterogeneous cluster "
                    "management — a more powerful node can be assigned more vNodes to "
                    "carry a proportionally larger share. The trade-off is a slightly "
                    "larger in-memory token table, which is negligible at practical "
                    "cluster sizes."
                ),
            },
            {
                "heading": "Replication",
                "icon": "🧩",
                "content": (
                    "Every shard is stored on exactly R distinct physical nodes, "
                    "where R is the Replication Factor. After a key is placed on its "
                    "primary node (first clockwise token), it is synchronously or "
                    "asynchronously written to the next R-1 distinct physical nodes "
                    "going clockwise — these are the replica nodes. This provides: "
                    "(1) Fault tolerance — the cluster can survive the loss of up to "
                    "R-1 nodes without data loss. (2) Read scalability — read "
                    "requests can be served by any replica, distributing read load. "
                    "The consistency model controls the trade-off: quorum reads "
                    "(R/2+1 acks) give strong consistency; eventual consistency "
                    "allows any replica to serve reads with lower latency. Increasing "
                    "R also increases storage cost and write latency linearly — a "
                    "direct CAP theorem trade-off between availability and "
                    "performance."
                ),
            },
            {
                "heading": "Sharding",
                "icon": "🗂",
                "content": (
                    "Sharding partitions a logically unified dataset into smaller "
                    "independent subsets (shards), each owned by a different node. "
                    "In ScaleLens, the shard key is the document's ID hash, producing "
                    "a stateless, deterministic mapping with no central coordinator. "
                    "This unlocks horizontal write scalability: since shards are "
                    "independent, concurrent writes to different documents never "
                    "contend. The number of shards is tuned to be significantly "
                    "larger than the current node count (e.g., 1024 shards on 8 "
                    "nodes) so that when nodes are added, whole shards can migrate "
                    "rather than requiring shard splits — a much cheaper operation. "
                    "The primary weakness of hash-based sharding is that range "
                    "queries (e.g., 'all documents created between dates X and Y') "
                    "require scatter-gather across all shards, since range order is "
                    "not preserved by hashing."
                ),
            },
            {
                "heading": "Search Engine Design",
                "icon": "🔍",
                "content": (
                    "Full-text search is powered by an Inverted Index — the canonical "
                    "data structure used by every major search engine (Elasticsearch, "
                    "Solr, Lucene). Instead of scanning all documents sequentially "
                    "(O(N) per query), the inverted index pre-computes a mapping from "
                    "each unique term to the set of document IDs containing it. At "
                    "query time, a multi-term lookup is a series of sorted-set "
                    "intersections, reducing search to O(K) where K is the posting "
                    "list size. In a distributed context, the index is partitioned "
                    "across nodes using the same consistent hashing ring. A query "
                    "fans out to all shards (scatter phase), each shard returns its "
                    "local top-K results, and the coordinator merges and re-ranks "
                    "them (gather phase). Scoring uses TF-IDF weighting: terms rare "
                    "across the corpus score higher, incentivising precision. This "
                    "approach trades higher indexing time and storage for "
                    "sub-millisecond query latency at scale."
                ),
            },
            {
                "heading": "Failure Recovery",
                "icon": "🛡",
                "content": (
                    "Node failure is treated as a normal operational event, not an "
                    "exception. Each node broadcasts heartbeats to a gossip layer; "
                    "missed heartbeats trigger a failure detector which marks the "
                    "node as DOWN. The consistent hash ring is immediately updated "
                    "to remove that node's vTokens. Ownership of its key ranges "
                    "passes to the next live node clockwise, which already holds "
                    "replicas — so no data migration is needed for reads. In the "
                    "background, a hinted-handoff or read-repair mechanism ensures "
                    "replica counts are restored by streaming the missing shard data "
                    "to a replacement node. The cluster remains available throughout "
                    "(AP in CAP terms) at the cost of possible stale reads if "
                    "eventual consistency is configured. For strong consistency, "
                    "quorum writes would be blocked until the replica count is "
                    "restored — but that would sacrifice availability, which is "
                    "typically unacceptable for search workloads."
                ),
            },
            {
                "heading": "Capacity Planning",
                "icon": "📈",
                "content": (
                    "Capacity Planning answers the question: 'Given today's workload "
                    "and growth rate, when do we need to provision more nodes, and "
                    "how many?' ScaleLens models this with a compound growth formula: "
                    "projected_requests(t) = baseline × (1 + g)^t, where g is the "
                    "monthly growth rate. Storage is derived from ingestion rate × "
                    "average payload × retention period × replication factor. Node "
                    "count is then back-calculated from a target utilisation ceiling "
                    "(typically 70%) to leave headroom for traffic spikes. The "
                    "planner also estimates cost by multiplying node count against "
                    "cloud instance pricing. The output — a 3/6/12-month forecast — "
                    "allows engineering and finance teams to align on infrastructure "
                    "spend before bottlenecks appear. The most critical insight: "
                    "capacity changes always lag demand, so you must forecast "
                    "proactively rather than reactively."
                ),
            },
            {
                "heading": "System Tradeoffs",
                "icon": "⚖",
                "content": (
                    "Every design choice in ScaleLens involves explicit trade-offs. "
                    "(1) Availability vs Consistency (CAP): ScaleLens prioritises AP "
                    "— the system stays available during network partitions, accepting "
                    "eventual consistency. This is the right call for search, where a "
                    "slightly stale result is far preferable to a 503 error. "
                    "(2) Replication Factor vs Cost: Higher RF improves availability "
                    "and read throughput but multiplies storage costs and write "
                    "latency linearly. RF=3 is the industry default (e.g., Kafka, "
                    "HDFS, Cassandra). (3) Scatter-Gather vs Centralised Index: "
                    "Scatter-gather is simple to implement and scales linearly, but "
                    "tail latency is dominated by the slowest shard. A centralised "
                    "global index avoids this but becomes a bottleneck and single "
                    "point of failure. (4) Hash Sharding vs Range Sharding: Hash "
                    "sharding gives uniform distribution but kills range query "
                    "performance. Range sharding enables efficient range scans but "
                    "creates hotspot risk. (5) vNode count: More vNodes improve "
                    "balance but increase memory usage and token table management "
                    "overhead. These are not bugs — they are intentional design "
                    "choices made by weighing workload characteristics."
                ),
            },
        ],
    }
