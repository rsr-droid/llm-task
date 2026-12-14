"""Task 23: hybrid search with reciprocal rank fusion"""

import pytest

from tests.fake_embedder import KeywordFeatureEmbedder
from triage.evals.retrieval import main
from triage.hybrid import HybridIndex, reciprocal_rank_fusion
from triage.search import Chunk, Hit


def hit(chunk_id, score=0.5):
    return Hit(Chunk(chunk_id, chunk_id.split("#")[0], f"text of {chunk_id}"), score)


class StubIndex:
    def __init__(self, hits):
        self.hits = hits
        self.searches = []
        self.added = []

    def add(self, chunks):
        self.added.extend(chunks)

    def search(self, query, k=3, min_score=0.0):
        self.searches.append((query, k, min_score))
        return [h for h in self.hits if h.score >= min_score][:k]


def test_rrf_sums_one_over_rrf_k_plus_rank():
    fused = reciprocal_rank_fusion([[hit("a#1"), hit("b#1"), hit("c#1")], [hit("b#1", 0.9), hit("d#1", 0.8)]])
    assert [h.chunk.id for h in fused] == ["b#1", "a#1", "d#1", "c#1"]
    assert [h.score for h in fused] == pytest.approx([1 / 62 + 1 / 61, 1 / 61, 1 / 62, 1 / 63])


def test_rrf_matches_chunks_by_id_and_keeps_first_appearance_on_ties():
    fused = reciprocal_rank_fusion([[hit("a#1"), hit("b#1")], [hit("b#1", 0.1), hit("a#1", 0.1)]], rrf_k=10)
    assert [h.chunk.id for h in fused] == ["a#1", "b#1"]
    assert fused[0].score == pytest.approx(1 / 11 + 1 / 12)


def test_rrf_of_nothing_is_empty():
    assert reciprocal_rank_fusion([[], []]) == []


def test_asks_each_index_for_the_candidates_with_min_score():
    keyword, vector = StubIndex([]), StubIndex([])
    HybridIndex(keyword, vector, candidates=10).search("frozen card", k=3, min_score=0.2)
    HybridIndex(keyword, vector, candidates=10).search("frozen card", k=15)
    assert keyword.searches == vector.searches == [("frozen card", 10, 0.2), ("frozen card", 15, 0.0)]


def test_returns_the_top_k_by_fused_rank():
    keyword = StubIndex([hit("a#1", 0.9), hit("b#1", 0.5), hit("c#1", 0.4)])
    vector = StubIndex([hit("b#1", 0.8), hit("c#1", 0.7), hit("d#1", 0.6)])
    results = HybridIndex(keyword, vector).search("q", k=2)
    assert [h.chunk.id for h in results] == ["b#1", "c#1"]
    assert [h.score for h in results] == pytest.approx([1 / 62 + 1 / 61, 1 / 63 + 1 / 62])


def test_hits_with_no_score_are_dropped_before_fusing():
    keyword = StubIndex([hit("a#1", 0.4), hit("x#1", 0.0)])
    vector = StubIndex([hit("b#1", 0.7)])
    assert [h.chunk.id for h in HybridIndex(keyword, vector).search("q", k=5)] == ["a#1", "b#1"]


def test_add_adds_to_both_indexes():
    keyword, vector = StubIndex([]), StubIndex([])
    chunks = [Chunk("a#1", "a", "text")]
    HybridIndex(keyword, vector).add(chunks)
    assert keyword.added == vector.added == chunks


def test_retrieval_eval_prints_a_hybrid_line(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("VOYAGE_API_KEY", "test-key")
    monkeypatch.setattr("triage.embeddings.VoyageEmbedder", KeywordFeatureEmbedder)
    monkeypatch.setattr("triage.evals.retrieval.VoyageEmbedder", KeywordFeatureEmbedder, raising=False)
    monkeypatch.setattr("triage.evals.retrieval.EMBEDDING_CACHE", tmp_path / "cache.json")
    assert main(["--k", "3"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert [line.split(":")[0] for line in lines] == ["keyword", "vector", "hybrid"]
    assert lines[2] == "hybrid: recall@3 81.2%  MRR 0.74  misses: r13, r14, r15"
