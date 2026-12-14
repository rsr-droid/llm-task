"""Measuring retrieval: does the right policy come back in the top k? (Task 22)

Usage: python -m triage.evals.retrieval [--k 3]
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path

from triage.config import DATA_DIR
from triage.policy_qa import Index

RETRIEVAL_CASES = DATA_DIR / "retrieval_cases.jsonl"
EMBEDDING_CACHE = DATA_DIR / ".embedding_cache.json"


@dataclass(frozen=True)
class RetrievalCase:
    id: str
    question: str
    expected_policy: str


def load_retrieval_cases(path: Path = RETRIEVAL_CASES) -> list[RetrievalCase]:
    return [RetrievalCase(**json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def first_correct_rank(index: Index, case: RetrievalCase, k: int) -> int | None:
    """1-based rank of the first hit from the expected policy in the top k, or None."""
    # >>> TASK 22
    for rank, hit in enumerate(index.search(case.question, k=k), start=1):
        if hit.chunk.policy == case.expected_policy:
            return rank
    return None
    # <<< TASK 22


def recall_at_k(index: Index, cases: list[RetrievalCase], k: int) -> float:
    """Share of cases with a hit from the expected policy in the top k."""
    # >>> TASK 22
    if not cases:
        raise ValueError("No cases")
    return sum(first_correct_rank(index, case, k) is not None for case in cases) / len(cases)
    # <<< TASK 22


def mean_reciprocal_rank(index: Index, cases: list[RetrievalCase], k: int) -> float:
    """Mean of 1/rank of the first correct hit (0 when there isn't one in the top k)."""
    # >>> TASK 22
    if not cases:
        raise ValueError("No cases")
    ranks = [first_correct_rank(index, case, k) for case in cases]
    return sum(1 / rank if rank else 0.0 for rank in ranks) / len(cases)
    # <<< TASK 22


def misses(index: Index, cases: list[RetrievalCase], k: int) -> list[str]:
    # >>> TASK 22
    return [case.id for case in cases if first_correct_rank(index, case, k) is None]
    # <<< TASK 22


def format_comparison(indexes: dict[str, Index], cases: list[RetrievalCase], k: int) -> str:
    """One line per index: '<name>: recall@<k> <pct>  MRR <x.xx>  misses: <ids or none>'."""
    # >>> TASK 22
    lines = []
    for name, index in indexes.items():
        missed = misses(index, cases, k)
        lines.append(
            f"{name}: recall@{k} {recall_at_k(index, cases, k):.1%}  "
            f"MRR {mean_reciprocal_rank(index, cases, k):.2f}  misses: {', '.join(missed) or 'none'}"
        )
    return "\n".join(lines)
    # <<< TASK 22


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 22
    from triage.embeddings import CachedEmbedder, VoyageEmbedder
    from triage.search import KeywordIndex, VectorIndex, chunk_all, load_policies

    parser = argparse.ArgumentParser(description="Compare keyword, vector and hybrid retrieval")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--keyword-only", action="store_true", help="skip the vector index (no Voyage needed)")
    args = parser.parse_args(argv)
    if not args.keyword_only and not (os.getenv("VOYAGE_API_KEY") or os.getenv("VOYAGE_MODEL", "").endswith("-nano")):
        parser.error("set VOYAGE_API_KEY, or VOYAGE_MODEL=voyage-4-nano to run locally, or use --keyword-only")
    chunks = chunk_all(load_policies())
    keyword = KeywordIndex()
    keyword.add(chunks)
    indexes: dict[str, Index] = {"keyword": keyword}
    if not args.keyword_only:
        vector = VectorIndex(CachedEmbedder(VoyageEmbedder(), EMBEDDING_CACHE))
        vector.add(chunks)
        indexes["vector"] = vector
        # >>> TASK 23
        from triage.hybrid import HybridIndex

        indexes["hybrid"] = HybridIndex(keyword, vector)  # both already hold the chunks
        # <<< TASK 23
    print(format_comparison(indexes, load_retrieval_cases(), args.k))
    return 0
    # <<< TASK 22


if __name__ == "__main__":
    raise SystemExit(main())
