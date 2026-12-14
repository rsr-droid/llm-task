"""Chunking policy documents and searching them: keyword (given) and vector (Task 20)."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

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


def load_policies(folder: Path = POLICIES_DIR) -> dict[str, str]:
    """{policy_id: text} for every .md file, where the ID is the file name without .md."""
    return {path.stem: path.read_text() for path in sorted(folder.glob("*.md"))}


def chunk_policy(policy_id: str, text: str, max_chars: int = 500) -> list[Chunk]:
    """Split a policy into chunks of whole paragraphs, each at most max_chars where possible."""
    # STAGE 1 - paragraphs.
    # Split at blank lines (\n, any whitespace, \n - so "\n  \n" and "\n\n\n" count as one break),
    # drop empty/whitespace-only bits (if p.strip()), and collapse whitespace inside each paragraph
    # to single spaces (split() on any whitespace, then join with " ").
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text) if p.strip()]

    # STAGE 2 - break up LONG paragraphs into pieces of at most max_chars ("packing books into boxes").
    pieces: list[str] = []
    for paragraph in paragraphs:
        # Short paragraph: keep it whole as one piece, no splitting needed.
        if len(paragraph) <= max_chars:
            pieces.append(paragraph)
            continue
        # Long paragraph: split into sentences, then pack sentences into boxes.
        current = ""  # the box being filled; a fresh box for every long paragraph
        # Lookbehind (?<=[.!?]): only cut the whitespace that comes right after . ! or ?
        # The punctuation is checked but not cut, so it stays on the sentence.
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            # +1 for the joining space. If the box has something and this sentence won't fit...
            if current and len(current) + 1 + len(sentence) > max_chars:
                pieces.append(current)  # ...close the box
                current = sentence      # ...and open a new box with this sentence
            else:
                # Fits (or box is empty): add with a space. strip() only removes the leading
                # space you'd get when current is "" - it never touches spaces in the middle.
                # A single sentence longer than max_chars ends up alone in its box (req 2).
                current = f"{current} {sentence}".strip()
        # The last box is never pushed out by a "next sentence", so save it after the loop.
        if current:
            pieces.append(current)

    # STAGE 3 - merge NEIGHBOURING pieces (even across paragraphs) while they fit.
    # Stage 2 only split big things; this joins small ones (headings, one-liners) so chunks keep context.
    # merged[-1] is the open box; it always ends with the piece just before `piece`, so only neighbours join.
    merged: list[str] = []
    for piece in pieces:
        # `if merged` = is there a box yet? (empty list is falsy; `and` short-circuits, so
        # merged[-1] is never read on an empty list). +2 for the "\n\n" joiner.
        if merged and len(merged[-1]) + 2 + len(piece) <= max_chars:
            merged[-1] = f"{merged[-1]}\n\n{piece}"  # fits: add to the last box, blank line between
        else:
            merged.append(piece)  # first piece, or doesn't fit: start a new box
    # No "save the last box" needed here: the open box already lives inside merged.

    # STAGE 4 - wrap as Chunks with IDs <policy_id>#1, #2, ... (enumerate counts from 1).
    return [Chunk(id=f"{policy_id}#{n}", policy=policy_id, text=chunk) for n, chunk in enumerate(merged, start=1)]
    # <<< TASK 20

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
        if not chunks:
            return
        # Embed all chunk texts in one call as "document" (req 5). embed returns a list of lists,
        # one vector per text, so np.array makes it a matrix of shape (n_chunks, dim).
        # Normalise now so every row is unit length - search then only needs dot products.
        vectors = _normalise(np.array(self.embedder.embed([c.text for c in chunks], "document"), dtype=float))
        # First add: the (0, 0) placeholder has 0 columns and can't vstack with (n, dim), so just take
        # the new matrix. Later adds: stack the new rows under the old ones (same dim, same model).
        self._matrix = vectors if not self.chunks else np.vstack([self._matrix, vectors])
        # extend (not append): add each Chunk separately so row i of _matrix <-> self.chunks[i].
        self.chunks.extend(chunks)

    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]:
        """The k best chunks with cosine similarity of at least min_score, best first; ties keep index order."""
        # Empty index (or nothing asked for): return early, before calling the embedder (req 7).
        if not self.chunks or k < 1:
            return []
        # embed takes a LIST of texts, so wrap the query in [query]; input_type "query" (req 5).
        # Normalise the (1, dim) result to unit length, then [0] takes the single row out -> shape (dim,).
        query_vector = _normalise(np.array(self.embedder.embed([query], "query"), dtype=float))[0]
        # (n_chunks, dim) @ (dim,) -> (n_chunks,): one dot product per chunk. Both sides are unit
        # length, so each dot product IS the cosine similarity (req 6).
        scores = self._matrix @ query_vector
        # argsort returns ROW NUMBERS, smallest first. -scores makes it best first.
        # kind="stable" keeps tied scores in the order chunks were added (req 7).
        # (Reversing an ascending sort would flip ties, so negate instead.)
        order = np.argsort(-scores, kind="stable")
        # Walk rows best first, skip any below min_score, row i -> self.chunks[i].
        # float() turns np.float64 into a plain Python float (safer for JSON later in Task 21).
        hits = [Hit(self.chunks[i], float(scores[i])) for i in order if scores[i] >= min_score]
        return hits[:k]  # at most k hits


def _normalise(matrix: np.ndarray) -> np.ndarray:
    # One length per ROW (axis=1 = squash across the columns of each row).
    # keepdims=True keeps shape (n, 1) instead of (n,), so the division below goes row by row.
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    # A zero vector has length 0: divide it by 1 instead, so it stays all zeros (no divide-by-zero).
    norms[norms == 0] = 1.0
    # Each row / its own length -> every non-zero row now has length 1.
    return matrix / norms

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
