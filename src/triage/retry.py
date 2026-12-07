"""Retrying calls to the Anthropic API (Task 4)."""

from __future__ import annotations

import logging
import random
import time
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
    # >>> TASK 4
    sleep = sleep or time.sleep
    rng = rng or random.random
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except RETRYABLE_ERRORS as error:
            if attempt == max_attempts:
                raise
            delay = min(max_delay, base_delay * 2 ** (attempt - 1)) * (1 + 0.1 * rng())
            retry_after = _retry_after_seconds(error)
            if retry_after is not None:
                delay = min(max_delay, retry_after)
            logger.warning(f"Retrying after {type(error).__name__} (attempt {attempt} of {max_attempts})")
            sleep(delay)
    raise AssertionError("unreachable")
    # <<< TASK 4


def _retry_after_seconds(error: Exception) -> float | None:
    """Seconds from a Retry-After header on an API error, or None if there isn't one."""
    # >>> TASK 4
    response = getattr(error, "response", None)
    if response is None:
        return None
    value = response.headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None
    # <<< TASK 4
