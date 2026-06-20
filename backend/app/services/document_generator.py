"""Synthetic document generation for the Search Engine module.

Produces deterministic, varied documents from a small vocabulary so that the
index has realistic term overlap. Deterministic (seeded) output keeps demos and
tests reproducible.
"""

from __future__ import annotations

import random

from app.core.inverted_index import Document

_TOPICS = [
    "distributed systems",
    "consistent hashing",
    "load balancing",
    "replication",
    "sharding",
    "caching layer",
    "message queue",
    "inverted index",
    "search latency",
    "throughput",
    "fault tolerance",
    "horizontal scaling",
    "data partitioning",
    "eventual consistency",
    "quorum reads",
    "write ahead log",
    "capacity planning",
    "hot shard",
]
_VERBS = ["improves", "reduces", "scales", "balances", "optimizes", "handles"]
_NOUNS = ["queries", "requests", "storage", "traffic", "nodes", "shards"]


def generate_documents(count: int, seed: int = 42) -> list[Document]:
    """Generate ``count`` synthetic documents."""
    rng = random.Random(seed)
    docs: list[Document] = []
    for i in range(count):
        topic = rng.choice(_TOPICS)
        title = f"{topic.title()} #{i}"
        sentences = []
        for _ in range(rng.randint(2, 5)):
            sentences.append(f"{rng.choice(_TOPICS)} {rng.choice(_VERBS)} {rng.choice(_NOUNS)}")
        docs.append(Document(id=i, title=title, body=". ".join(sentences)))
    return docs
