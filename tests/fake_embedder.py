"""Fakes for embedding tests: a keyword-feature embedder and a stand-in for the Voyage client."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

VOCABULARY = [
    "card",
    "freeze",
    "frozen",
    "unfreeze",
    "fraud",
    "refund",
    "payment",
    "payments",
    "safe",
    "account",
    "overdraft",
    "fee",
    "interest",
    "student",
    "replacement",
    "lost",
    "arrive",
    "limit",
    "payee",
    "transfer",
    "passcode",
    "locked",
    "app",
    "phone",
    "code",
    "wallet",
    "money",
    "move",
    "unauthorised",
    "stolen",
]


class KeywordFeatureEmbedder:
    """Deterministic vectors: one dimension per VOCABULARY word, counting matches (plurals and -ed folded in).

    Vectors are deliberately NOT normalised, so code that forgets to normalise ranks long texts too high.
    """

    model = "fake-keywords"

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], str]] = []

    def embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        self.calls.append((list(texts), input_type))
        return [self.vector(text) for text in texts]

    @staticmethod
    def vector(text: str) -> list[float]:
        words = re.findall(r"[a-z]+", text.lower())
        return [float(sum(1 for w in words if w == term or w.rstrip("s") == term)) for term in VOCABULARY]


@dataclass
class FakeEmbeddingsResult:
    embeddings: list[list[float]]
    total_tokens: int


@dataclass
class FakeVoyageClient:
    """Records embed() calls the way voyageai.Client receives them."""

    calls: list[dict] = field(default_factory=list)

    def embed(self, texts, model=None, input_type=None, truncation=True, output_dtype=None, output_dimension=None):
        self.calls.append({"texts": list(texts), "model": model, "input_type": input_type})
        return FakeEmbeddingsResult(
            embeddings=[[float(len(t)), 1.0] for t in texts], total_tokens=sum(len(t.split()) for t in texts)
        )
