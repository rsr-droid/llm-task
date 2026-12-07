"""Embeddings with Voyage AI, plus a cache so unchanged text is never embedded twice (Task 19).

Anthropic doesn't offer an embedding model; its docs point to Voyage AI. Use VOYAGE_MODEL=voyage-4 with a
VOYAGE_API_KEY, or VOYAGE_MODEL=voyage-4-nano to run locally with no key (pip install "voyageai[local]").
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Literal, Protocol

InputType = Literal["document", "query"]
DEFAULT_MODEL = "voyage-4"


class Embedder(Protocol):
    def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]: ...


class VoyageEmbedder:
    """Embeds text with the Voyage AI client, in batches."""

    def __init__(self, client: Any = None, model: str | None = None, batch_size: int = 128) -> None:
        if client is None:
            import voyageai

            client = voyageai.Client()
        self.client = client
        self.model = model or os.getenv("VOYAGE_MODEL", DEFAULT_MODEL)
        self.batch_size = batch_size
        self.calls = 0
        self.total_tokens = 0

    def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]:
        """One vector per text, in the same order. Sends at most batch_size texts per request."""
        # >>> TASK 19
        if input_type not in ("document", "query"):
            raise ValueError("input_type must be 'document' or 'query'")
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            result = self.client.embed(batch, model=self.model, input_type=input_type)
            self.calls += 1
            self.total_tokens += result.total_tokens
            vectors.extend(result.embeddings)
        return vectors
        # <<< TASK 19


class CachedEmbedder:
    """Wraps another embedder and caches vectors by a hash of the model, input type and text."""

    def __init__(self, inner: Embedder, cache_path: Path | None = None) -> None:
        self.inner = inner
        self.cache_path = cache_path
        self.hits = 0
        self.misses = 0
        self._cache: dict[str, list[float]] = {}
        if cache_path is not None and cache_path.exists():
            self._cache = json.loads(cache_path.read_text())

    def key(self, text: str, input_type: InputType) -> str:
        """sha256 of '<model>\\n<input_type>\\n<text>', where model is the inner embedder's `model` or ''."""
        # >>> TASK 19
        model = getattr(self.inner, "model", "")
        return hashlib.sha256(f"{model}\n{input_type}\n{text}".encode()).hexdigest()
        # <<< TASK 19

    def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]:
        """Embed only texts not already cached, in one call, each distinct text once; return all in order."""
        # >>> TASK 19
        keys = [self.key(text, input_type) for text in texts]
        missing: dict[str, str] = {}
        for text, key in zip(texts, keys):
            if key in self._cache:
                self.hits += 1
            elif key not in missing:
                missing[key] = text
                self.misses += 1
            else:
                self.hits += 1
        if missing:
            vectors = self.inner.embed(list(missing.values()), input_type)
            self._cache.update(zip(missing.keys(), vectors))
            if self.cache_path is not None:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                self.cache_path.write_text(json.dumps(self._cache))
        return [self._cache[key] for key in keys]
        # <<< TASK 19
