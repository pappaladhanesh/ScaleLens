"""Inverted index implementation for the Search Engine module.

An inverted index maps each *term* to the set of documents that contain it.
This is the same core data structure behind Lucene / Elasticsearch and is the
classic answer to "how do you make search fast?" in a system-design interview.

Why it matters (complexity):
    * Full scan      : O(N * L)  -- inspect every doc (N) of length L per query.
    * Indexed lookup : ~O(T + R) -- T terms in the query, R matching docs.

The index trades a one-time O(N * L) build cost (and extra storage) for query
time that scales with the number of *matches* rather than the corpus size.

Relevance here uses a lightweight TF-based score (term frequency summed across
query terms). It is intentionally simple but mirrors the shape of TF-IDF so it
is easy to extend and easy to discuss.
"""

from __future__ import annotations

import re
import time
from collections import defaultdict
from dataclasses import dataclass, field

# Split on any non-alphanumeric run; lowercase for case-insensitive matching.
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Lowercase and split text into alphanumeric terms."""
    return _TOKEN_RE.findall(text.lower())


@dataclass
class Document:
    """A searchable document."""

    id: int
    title: str
    body: str

    @property
    def text(self) -> str:
        return f"{self.title} {self.body}"


@dataclass
class SearchHit:
    """A single search result with its relevance score."""

    id: int
    title: str
    score: float


@dataclass
class SearchResult:
    """Outcome of a query: hits plus the metrics used for comparison."""

    hits: list[SearchHit]
    latency_ms: float
    documents_scanned: int
    strategy: str  # "indexed" | "full_scan"


@dataclass
class InvertedIndex:
    """In-memory inverted index over a fixed set of documents."""

    documents: list[Document]
    # term -> {doc_id -> term frequency in that doc}
    postings: dict[str, dict[int, int]] = field(default_factory=dict)
    build_time_ms: float = 0.0
    _by_id: dict[int, Document] = field(default_factory=dict)

    def build(self) -> None:
        """Construct the postings lists. Cost: O(N * L)."""
        start = time.perf_counter()
        postings: dict[str, dict[int, int]] = defaultdict(lambda: defaultdict(int))
        for doc in self.documents:
            for term in tokenize(doc.text):
                postings[term][doc.id] += 1
        # Freeze defaultdicts into plain dicts.
        self.postings = {t: dict(p) for t, p in postings.items()}
        self._by_id = {d.id: d for d in self.documents}
        self.build_time_ms = (time.perf_counter() - start) * 1000

    @property
    def unique_terms(self) -> int:
        return len(self.postings)

    @property
    def total_postings(self) -> int:
        """Number of (term, doc) entries -- a proxy for index size."""
        return sum(len(p) for p in self.postings.values())

    def search_indexed(self, query: str) -> SearchResult:
        """Resolve a query via postings lists. Cost: ~O(T + R).

        Only documents that appear in at least one query term's postings list
        are scored, so ``documents_scanned`` is the size of the candidate set
        rather than the whole corpus.
        """
        start = time.perf_counter()
        terms = tokenize(query)
        scores: dict[int, float] = defaultdict(float)
        candidates: set[int] = set()
        for term in terms:
            for doc_id, tf in self.postings.get(term, {}).items():
                scores[doc_id] += tf
                candidates.add(doc_id)
        hits = self._rank(scores)
        latency = (time.perf_counter() - start) * 1000
        return SearchResult(
            hits=hits,
            latency_ms=round(latency, 4),
            documents_scanned=len(candidates),
            strategy="indexed",
        )

    def search_full_scan(self, query: str) -> SearchResult:
        """Resolve a query by scanning every document. Cost: O(N * L).

        Provided for side-by-side comparison with the indexed path.
        """
        start = time.perf_counter()
        terms = tokenize(query)
        scores: dict[int, float] = {}
        for doc in self.documents:
            doc_terms = tokenize(doc.text)
            score = sum(doc_terms.count(t) for t in terms)
            if score > 0:
                scores[doc.id] = float(score)
        hits = self._rank(scores)
        latency = (time.perf_counter() - start) * 1000
        return SearchResult(
            hits=hits,
            latency_ms=round(latency, 4),
            documents_scanned=len(self.documents),
            strategy="full_scan",
        )

    def _rank(self, scores: dict[int, float]) -> list[SearchHit]:
        """Sort scored docs descending and resolve titles."""
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        return [
            SearchHit(id=doc_id, title=self._by_id[doc_id].title, score=score)
            for doc_id, score in ranked
        ]

    def term_mappings(self, limit: int = 20) -> list[tuple[str, list[int]]]:
        """Sample of term -> document-id mappings for visualization."""
        sample = sorted(self.postings.items(), key=lambda kv: len(kv[1]), reverse=True)[:limit]
        return [(term, sorted(docs.keys())) for term, docs in sample]
