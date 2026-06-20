"""Business logic for the Search Engine module.

Builds inverted indexes, runs indexed/full-scan searches, persists index
metadata + statistics to MongoDB, and keeps built indexes in an in-process
cache so subsequent queries are fast. Kept free of FastAPI imports so it is
unit-testable and reusable.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone

from cachetools import LRUCache
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.inverted_index import Document, InvertedIndex
from app.schemas.search import (
    IndexBuildRequest,
    IndexBuildResponse,
    IndexStats,
    SearchComparisonResponse,
    SearchHitOut,
    SearchRequest,
    SearchStrategyResult,
    TermMapping,
)
from app.services.document_generator import generate_documents

_COLLECTION = "search_indexes"

# In-process cache of built indexes keyed by index_id. An index is rebuilt from
# persisted documents on a cache miss (e.g. after a restart).
_INDEX_CACHE: LRUCache = LRUCache(maxsize=10)


def _materialize_documents(req: IndexBuildRequest) -> list[Document]:
    """Use uploaded documents when present, else generate synthetic ones."""
    if req.documents:
        return [Document(id=i, title=d.title, body=d.body) for i, d in enumerate(req.documents)]
    return generate_documents(req.doc_count)


def _percent_change(baseline: float, candidate: float) -> float:
    """Percentage reduction of ``candidate`` relative to ``baseline``."""
    if baseline <= 0:
        return 0.0
    return round((baseline - candidate) / baseline * 100, 2)


async def build_index(db: AsyncIOMotorDatabase, req: IndexBuildRequest) -> IndexBuildResponse:
    """Build an inverted index, cache it, and persist its metadata."""
    documents = _materialize_documents(req)
    index = InvertedIndex(documents=documents)
    await asyncio.to_thread(index.build)

    index_id = uuid.uuid4().hex
    _INDEX_CACHE[index_id] = index
    created_at = datetime.now(timezone.utc)

    # Persist documents + stats so the index can be rebuilt on a cache miss.
    await db[_COLLECTION].insert_one(
        {
            "index_id": index_id,
            "created_at": created_at,
            "document_count": len(documents),
            "unique_terms": index.unique_terms,
            "total_postings": index.total_postings,
            "build_time_ms": index.build_time_ms,
            "documents": [{"id": d.id, "title": d.title, "body": d.body} for d in documents],
        }
    )

    stats = IndexStats(
        index_id=index_id,
        document_count=len(documents),
        unique_terms=index.unique_terms,
        total_postings=index.total_postings,
        build_time_ms=round(index.build_time_ms, 4),
        created_at=created_at,
    )
    mappings = [TermMapping(term=t, document_ids=ids) for t, ids in index.term_mappings(limit=20)]
    return IndexBuildResponse(stats=stats, term_mappings=mappings)


async def _load_index(db: AsyncIOMotorDatabase, index_id: str) -> InvertedIndex | None:
    """Return a cached index, rebuilding from persisted docs on a cache miss."""
    if index_id in _INDEX_CACHE:
        return _INDEX_CACHE[index_id]
    doc = await db[_COLLECTION].find_one({"index_id": index_id})
    if not doc:
        return None
    documents = [
        Document(id=d["id"], title=d["title"], body=d["body"]) for d in doc.get("documents", [])
    ]
    index = InvertedIndex(documents=documents)
    await asyncio.to_thread(index.build)
    _INDEX_CACHE[index_id] = index
    return index


def _to_strategy_result(result, top_k: int) -> SearchStrategyResult:
    return SearchStrategyResult(
        strategy=result.strategy,
        latency_ms=result.latency_ms,
        documents_scanned=result.documents_scanned,
        hits=[SearchHitOut(id=h.id, title=h.title, score=h.score) for h in result.hits[:top_k]],
    )


async def search(db: AsyncIOMotorDatabase, req: SearchRequest) -> SearchComparisonResponse | None:
    """Run indexed and full-scan search and return a comparison."""
    index = await _load_index(db, req.index_id)
    if index is None:
        return None

    indexed = index.search_indexed(req.query)
    full_scan = index.search_full_scan(req.query)

    return SearchComparisonResponse(
        query=req.query,
        document_count=len(index.documents),
        indexed=_to_strategy_result(indexed, req.top_k),
        full_scan=_to_strategy_result(full_scan, req.top_k),
        latency_improvement_pct=_percent_change(full_scan.latency_ms, indexed.latency_ms),
        scan_reduction_pct=_percent_change(full_scan.documents_scanned, indexed.documents_scanned),
    )
