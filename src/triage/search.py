"""Chunking policy documents and searching them: keyword (given) and vector (Task 17)."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from triage.config import DATA_DIR
from triage.embeddings import Embedder

POLICIES_DIR = DATA_DIR / "policies"


@dataclass(frozen=True)
class Chunk:
    id: str
    policy: str
    text: str


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class Index(Protocol):
    """Anything with a search method: KeywordIndex, VectorIndex, or a stub in tests."""

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]: ...


def load_policies(folder: Path = POLICIES_DIR) -> dict[str, str]:
    """{policy_id: text} for every .md file, where the ID is the file name without .md."""
    return {path.stem: path.read_text() for path in sorted(folder.glob("*.md"))}


def chunk_policy(policy_id: str, text: str, max_chars: int = 500) -> list[Chunk]:
    """Split a policy into chunks of whole paragraphs, each at most max_chars where possible."""
    # >>> TASK 17
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()]
    pieces: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= max_chars:
            pieces.append(paragraph)
            continue
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            if current and len(current) + 1 + len(sentence) > max_chars:
                pieces.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            pieces.append(current)
    merged: list[str] = []
    for piece in pieces:
        if merged and len(merged[-1]) + 2 + len(piece) <= max_chars:
            merged[-1] = f"{merged[-1]}\n\n{piece}"
        else:
            merged.append(piece)
    return [Chunk(id=f"{policy_id}#{n}", policy=policy_id, text=chunk) for n, chunk in enumerate(merged, start=1)]
    # <<< TASK 17


def chunk_all(policies: dict[str, str], max_chars: int = 500) -> list[Chunk]:
    return [chunk for policy_id, text in policies.items() for chunk in chunk_policy(policy_id, text, max_chars)]


class VectorIndex:
    """An in-memory vector index: embed chunks once, then rank them by cosine similarity to a query."""

    def __init__(self, embedder: Embedder) -> None:
        self.embedder = embedder
        self.chunks: list[Chunk] = []
        self._matrix = np.zeros((0, 0))

    def add(self, chunks: list[Chunk]) -> None:
        """Embed the chunks as documents and add them to the index."""
        # >>> TASK 17
        if not chunks:
            return
        vectors = _normalise(np.array(self.embedder.embed([c.text for c in chunks], "document"), dtype=float))
        self._matrix = vectors if not self.chunks else np.vstack([self._matrix, vectors])
        self.chunks.extend(chunks)
        # <<< TASK 17

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]:
        """The k best chunks with cosine similarity of at least min_score, best first; ties keep index order."""
        # >>> TASK 17
        if not self.chunks or k < 1:
            return []
        query_vector = _normalise(np.array(self.embedder.embed([query], "query"), dtype=float))[0]
        scores = self._matrix @ query_vector
        order = np.argsort(-scores, kind="stable")
        hits = [Hit(self.chunks[i], float(scores[i])) for i in order if scores[i] >= min_score]
        return hits[:k]
        # <<< TASK 17


def _normalise(matrix: np.ndarray) -> np.ndarray:
    # >>> TASK 17
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms
    # <<< TASK 17


class KeywordIndex:
    """A TF-IDF keyword baseline with the same interface as VectorIndex (already working)."""

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._vectors: list[dict[str, float]] = []
        self._idf: dict[str, float] = {}

    @staticmethod
    def tokens(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", text.lower())

    def add(self, chunks: list[Chunk]) -> None:
        self.chunks.extend(chunks)
        documents = [Counter(self.tokens(c.text)) for c in self.chunks]
        n = len(documents)
        df = Counter(term for doc in documents for term in doc)
        self._idf = {term: math.log((1 + n) / (1 + count)) + 1 for term, count in df.items()}
        self._vectors = [self._weigh(doc) for doc in documents]

    def _weigh(self, counts: Counter) -> dict[str, float]:
        weights = {term: count * self._idf.get(term, 0.0) for term, count in counts.items()}
        norm = math.sqrt(sum(w * w for w in weights.values())) or 1.0
        return {term: w / norm for term, w in weights.items()}

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]:
        q = self._weigh(Counter(self.tokens(query)))
        scored = [(sum(w * v.get(t, 0.0) for t, w in q.items()), i) for i, v in enumerate(self._vectors)]
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        return [Hit(self.chunks[i], score) for score, i in scored if score >= min_score][:k]
