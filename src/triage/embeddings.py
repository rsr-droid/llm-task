"""Embeddings with Voyage AI, plus a cache so unchanged text is never embedded twice (Task 16).

Anthropic doesn't offer an embedding model; its docs point to Voyage AI. Use VOYAGE_MODEL=voyage-4 with a
VOYAGE_API_KEY, or VOYAGE_MODEL=voyage-4-nano to run locally with no key (pip install "voyageai[local]").
"""

from __future__ import annotations

import hashlib  # noqa: F401  (for your code)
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
        raise NotImplementedError("Task 16: see TASKS.md")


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
        raise NotImplementedError("Task 16: see TASKS.md")

    def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]:
        """Embed only texts not already cached, in one call, each distinct text once; return all in order."""
        raise NotImplementedError("Task 16: see TASKS.md")
