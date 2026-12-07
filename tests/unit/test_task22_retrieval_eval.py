"""Task 22: retrieval evaluation"""

import pytest

from triage.evals.retrieval import (
    RetrievalCase,
    first_correct_rank,
    format_comparison,
    mean_reciprocal_rank,
    misses,
    recall_at_k,
)
from triage.search import Chunk, Hit


class RankedIndex:
    """Returns a fixed ranking of policies for each question."""

    def __init__(self, rankings):
        self.rankings = rankings

    def search(self, query, k=3, min_score=0.0):
        return [Hit(Chunk(f"{p}#1", p, "text"), 1.0 - i / 10) for i, p in enumerate(self.rankings[query])][:k]


CASES = [RetrievalCase("r1", "q1", "a"), RetrievalCase("r2", "q2", "b"), RetrievalCase("r3", "q3", "c")]
INDEX = RankedIndex({"q1": ["a", "x", "y"], "q2": ["x", "b", "y"], "q3": ["x", "y", "z", "c"]})


def test_first_correct_rank():
    assert [first_correct_rank(INDEX, case, 3) for case in CASES] == [1, 2, None]
    assert first_correct_rank(INDEX, CASES[2], 4) == 4


def test_recall_mrr_and_misses():
    assert recall_at_k(INDEX, CASES, 3) == pytest.approx(2 / 3)
    assert mean_reciprocal_rank(INDEX, CASES, 3) == pytest.approx((1 + 0.5 + 0) / 3)
    assert misses(INDEX, CASES, 3) == ["r3"]


def test_empty_cases_raise():
    with pytest.raises(ValueError):
        recall_at_k(INDEX, [], 3)


def test_format_comparison():
    perfect = RankedIndex({"q1": ["a"], "q2": ["b"], "q3": ["c"]})
    assert format_comparison({"keyword": INDEX, "vector": perfect}, CASES, 3).splitlines() == [
        "keyword: recall@3 66.7%  MRR 0.50  misses: r3",
        "vector: recall@3 100.0%  MRR 1.00  misses: none",
    ]
