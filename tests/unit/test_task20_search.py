"""Task 20: chunking and vector search"""

import pytest

from tests.fake_embedder import KeywordFeatureEmbedder
from triage.search import Chunk, VectorIndex, chunk_all, chunk_policy, load_policies


def test_short_paragraphs_are_merged_up_to_max_chars():
    text = "# Title\n\nFirst paragraph here.\n\nSecond paragraph here."
    chunks = chunk_policy("p", text, max_chars=40)
    assert [c.text for c in chunks] == ["# Title\n\nFirst paragraph here.", "Second paragraph here."]
    assert [c.id for c in chunks] == ["p#1", "p#2"]
    assert {c.policy for c in chunks} == {"p"}


def test_whitespace_inside_a_paragraph_is_collapsed():
    [chunk] = chunk_policy("p", "One line\nwrapped   onto two.", max_chars=100)
    assert chunk.text == "One line wrapped onto two."


def test_long_paragraph_is_split_at_sentence_ends():
    paragraph = "Sentence one is here. Sentence two is here. Sentence three is here."
    chunks = chunk_policy("p", paragraph, max_chars=45)
    assert [c.text for c in chunks] == ["Sentence one is here. Sentence two is here.", "Sentence three is here."]


def test_real_policies_chunk_within_limit():
    chunks = chunk_all(load_policies(), max_chars=500)
    assert len({c.policy for c in chunks}) == 6
    assert all(len(c.text) <= 500 for c in chunks)
    assert len({c.id for c in chunks}) == len(chunks)


CHUNKS = [
    Chunk("a#1", "a", "card frozen freeze unfreeze card"),
    Chunk("b#1", "b", "fraud refund unauthorised payment"),
    Chunk("c#1", "c", "overdraft fee student interest " * 5),
]


def test_search_ranks_by_cosine_similarity():
    index = VectorIndex(KeywordFeatureEmbedder())
    index.add(CHUNKS)
    hits = index.search("my card is frozen", k=3)
    assert [h.chunk.id for h in hits][0] == "a#1"
    assert hits[0].score == pytest.approx(hits[0].score) and 0 < hits[0].score <= 1.0 + 1e-9


def test_long_repeated_text_doesnt_win_by_length():
    index = VectorIndex(KeywordFeatureEmbedder())
    index.add(CHUNKS)
    [top] = index.search("student fee", k=1)
    assert top.chunk.id == "c#1"
    assert top.score <= 1.0 + 1e-9


def test_k_and_min_score():
    index = VectorIndex(KeywordFeatureEmbedder())
    index.add(CHUNKS)
    assert len(index.search("card fraud", k=1)) == 1
    assert index.search("branch opening hours", k=3, min_score=0.1) == []


def test_documents_and_queries_use_the_right_input_type():
    embedder = KeywordFeatureEmbedder()
    index = VectorIndex(embedder)
    index.add(CHUNKS)
    index.search("card", k=1)
    assert [input_type for _, input_type in embedder.calls] == ["document", "query"]


def test_add_twice_appends():
    index = VectorIndex(KeywordFeatureEmbedder())
    index.add(CHUNKS[:1])
    index.add(CHUNKS[1:])
    assert [h.chunk.id for h in index.search("fraud refund", k=1)] == ["b#1"]


def test_empty_index_returns_nothing():
    assert VectorIndex(KeywordFeatureEmbedder()).search("card") == []
