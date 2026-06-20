"""Pydantic models for the Search Engine module."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DocumentInput(BaseModel):
    """A single document supplied by the client (e.g. parsed from CSV)."""

    title: str
    body: str = ""


class IndexBuildRequest(BaseModel):
    """Inputs for building an index over a corpus.

    If ``documents`` is omitted, ``doc_count`` synthetic documents are
    generated server-side.
    """

    doc_count: int = Field(
        500, ge=1, le=50_000, description="Synthetic docs to generate if none given."
    )
    documents: list[DocumentInput] | None = Field(
        default=None, description="Explicit documents (e.g. from CSV upload)."
    )


class IndexStats(BaseModel):
    """Statistics about a built index."""

    index_id: str
    document_count: int
    unique_terms: int
    total_postings: int
    build_time_ms: float
    created_at: datetime


class TermMapping(BaseModel):
    """A term and the documents it appears in (for visualization)."""

    term: str
    document_ids: list[int]


class IndexBuildResponse(BaseModel):
    """Result of building an index: stats + a sample of term mappings."""

    stats: IndexStats
    term_mappings: list[TermMapping]


class SearchRequest(BaseModel):
    """A query against a previously built index."""

    index_id: str
    query: str = Field(..., min_length=1)
    top_k: int = Field(10, ge=1, le=100, description="Max results to return.")


class SearchHitOut(BaseModel):
    id: int
    title: str
    score: float


class SearchStrategyResult(BaseModel):
    """Metrics + hits for one search strategy."""

    strategy: str
    latency_ms: float
    documents_scanned: int
    hits: list[SearchHitOut]


class SearchComparisonResponse(BaseModel):
    """Side-by-side comparison of indexed vs full-scan search."""

    query: str
    document_count: int
    indexed: SearchStrategyResult
    full_scan: SearchStrategyResult
    # Positive = indexed is faster. (full - indexed) / full * 100.
    latency_improvement_pct: float
    scan_reduction_pct: float
