"""Hybrid search: keyword and vector rankings merged with reciprocal rank fusion (Task 23)."""

from __future__ import annotations

from typing import Protocol

from triage.search import Chunk, Hit

RRF_K = 60


class SearchIndex(Protocol):
    def add(self, chunks: list[Chunk]) -> None: ...

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]: ...


def reciprocal_rank_fusion(rankings: list[list[Hit]], rrf_k: int = RRF_K) -> list[Hit]:
    """Merge rankings (each best first) into one, scoring each chunk by the sum of 1 / (rrf_k + rank)."""
    # >>> TASK 23
    chunks: dict[str, Chunk] = {}
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            chunks.setdefault(hit.chunk.id, hit.chunk)
            scores[hit.chunk.id] = scores.get(hit.chunk.id, 0.0) + 1 / (rrf_k + rank)
    order = list(chunks)
    order.sort(key=lambda chunk_id: -scores[chunk_id])
    return [Hit(chunks[chunk_id], scores[chunk_id]) for chunk_id in order]
    # <<< TASK 23


class HybridIndex:
    """Searches a keyword index and a vector index, then fuses their rankings."""

    def __init__(
        self, keyword: SearchIndex, vector: SearchIndex, candidates: int = 10, rrf_k: int = RRF_K
    ) -> None:
        self.keyword = keyword
        self.vector = vector
        self.candidates = candidates
        self.rrf_k = rrf_k

    def add(self, chunks: list[Chunk]) -> None:
        """Add the chunks to both indexes."""
        # >>> TASK 23
        self.keyword.add(chunks)
        self.vector.add(chunks)
        # <<< TASK 23

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]:
        """The k best chunks by fused rank. min_score is applied by each index to its own scores."""
        # >>> TASK 23
        n = max(k, self.candidates)
        rankings = [
            [hit for hit in index.search(query, k=n, min_score=min_score) if hit.score > 0]
            for index in (self.keyword, self.vector)
        ]
        return reciprocal_rank_fusion(rankings, self.rrf_k)[:k]
        # <<< TASK 23
