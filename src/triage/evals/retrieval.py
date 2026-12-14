"""Measuring retrieval: does the right policy come back in the top k? (Task 19)

Usage: python -m triage.evals.retrieval [--k 3]
"""

from __future__ import annotations

import argparse  # noqa: F401  (for your code)
import json
import os  # noqa: F401  (for your code)
from dataclasses import dataclass
from pathlib import Path

from triage.config import DATA_DIR
from triage.search import Index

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
    raise NotImplementedError("Task 19: see TASKS.md")


def recall_at_k(index: Index, cases: list[RetrievalCase], k: int) -> float:
    """Share of cases with a hit from the expected policy in the top k."""
    raise NotImplementedError("Task 19: see TASKS.md")


def mean_reciprocal_rank(index: Index, cases: list[RetrievalCase], k: int) -> float:
    """Mean of 1/rank of the first correct hit (0 when there isn't one in the top k)."""
    raise NotImplementedError("Task 19: see TASKS.md")


def misses(index: Index, cases: list[RetrievalCase], k: int) -> list[str]:
    raise NotImplementedError("Task 19: see TASKS.md")


def format_comparison(indexes: dict[str, Index], cases: list[RetrievalCase], k: int) -> str:
    """One line per index: '<name>: recall@<k> <pct>  MRR <x.xx>  misses: <ids or none>'."""
    raise NotImplementedError("Task 19: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 19: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
