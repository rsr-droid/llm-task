"""Retrying calls to the Anthropic API (Task 4)."""

from __future__ import annotations

import logging
from typing import Callable, TypeVar

import anthropic

logger = logging.getLogger(__name__)
T = TypeVar("T")

# Errors worth retrying: rate limits (429), server errors and overload (5xx, including 529), timeouts and
# dropped connections. Anything else (400, 401, 403, 404...) is a bug or a bad request and should fail fast.
RETRYABLE_ERRORS: tuple[type[Exception], ...] = (
    anthropic.RateLimitError,
    anthropic.InternalServerError,
    anthropic.APIConnectionError,
)


def call_with_retry(
    fn: Callable[[], T],
    *,
    max_attempts: int = 4,
    base_delay: float = 1.0,
    max_delay: float = 20.0,
    sleep: Callable[[float], None] | None = None,
    rng: Callable[[], float] | None = None,
) -> T:
    """Call `fn`, retrying retryable API errors with exponential backoff and jitter.

    `sleep` and `rng` default to time.sleep and random.random; tests pass their own.
    """
    raise NotImplementedError("Task 4: see TASKS.md")


def _retry_after_seconds(error: Exception) -> float | None:
    """Seconds from a Retry-After header on an API error, or None if there isn't one."""
    raise NotImplementedError("Task 4: see TASKS.md")
