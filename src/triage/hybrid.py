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
    raise NotImplementedError("Task 23: see TASKS.md")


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
        raise NotImplementedError("Task 23: see TASKS.md")

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]:
        """The k best chunks by fused rank. min_score is applied by each index to its own scores."""
        raise NotImplementedError("Task 23: see TASKS.md")
