"""Task 19: VoyageEmbedder and CachedEmbedder"""

import pytest

from tests.fake_embedder import FakeVoyageClient, KeywordFeatureEmbedder
from triage.embeddings import CachedEmbedder, VoyageEmbedder


def test_sends_model_and_input_type():
    client = FakeVoyageClient()
    VoyageEmbedder(client, model="voyage-4").embed(["hello world"], "query")
    assert client.calls == [{"texts": ["hello world"], "model": "voyage-4", "input_type": "query"}]


def test_batches_and_keeps_order():
    client = FakeVoyageClient()
    embedder = VoyageEmbedder(client, model="voyage-4", batch_size=2)
    vectors = embedder.embed(["a", "bb", "ccc", "dddd", "eeeee"], "document")
    assert [len(c["texts"]) for c in client.calls] == [2, 2, 1]
    assert [v[0] for v in vectors] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert (embedder.calls, embedder.total_tokens) == (3, 5)


def test_empty_input_makes_no_call():
    client = FakeVoyageClient()
    assert VoyageEmbedder(client, model="voyage-4").embed([], "document") == []
    assert client.calls == []


def test_rejects_unknown_input_type():
    with pytest.raises(ValueError):
        VoyageEmbedder(FakeVoyageClient(), model="voyage-4").embed(["x"], "passage")


def test_cache_skips_texts_it_has_seen():
    inner = KeywordFeatureEmbedder()
    cached = CachedEmbedder(inner)
    first = cached.embed(["card frozen", "fraud refund"], "document")
    second = cached.embed(["fraud refund", "card frozen", "new payee limit"], "document")
    assert [texts for texts, _ in inner.calls] == [["card frozen", "fraud refund"], ["new payee limit"]]
    assert second[:2] == [first[1], first[0]]
    assert (cached.hits, cached.misses) == (2, 3)


def test_duplicates_in_one_call_are_embedded_once():
    inner = KeywordFeatureEmbedder()
    vectors = CachedEmbedder(inner).embed(["card", "card", "fraud"], "document")
    assert inner.calls == [(["card", "fraud"], "document")]
    assert vectors[0] == vectors[1]


def test_query_and_document_are_cached_separately():
    inner = KeywordFeatureEmbedder()
    cached = CachedEmbedder(inner)
    cached.embed(["card"], "document")
    cached.embed(["card"], "query")
    assert len(inner.calls) == 2


def test_key_includes_the_model():
    a = CachedEmbedder(VoyageEmbedder(FakeVoyageClient(), model="voyage-4"))
    b = CachedEmbedder(VoyageEmbedder(FakeVoyageClient(), model="voyage-4-lite"))
    assert a.key("card", "document") != b.key("card", "document")


def test_cache_file_survives_a_restart(tmp_path):
    path = tmp_path / "cache" / "embeddings.json"
    CachedEmbedder(KeywordFeatureEmbedder(), path).embed(["card frozen"], "document")
    inner = KeywordFeatureEmbedder()
    CachedEmbedder(inner, path).embed(["card frozen"], "document")
    assert inner.calls == []
