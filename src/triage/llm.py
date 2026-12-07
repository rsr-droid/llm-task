"""A thin wrapper around the Anthropic client."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import anthropic

from triage.config import Settings

logger = logging.getLogger(__name__)


@dataclass
class Completion:
    text: str
    stop_reason: str | None
    input_tokens: int
    output_tokens: int


@dataclass
class UsageTotals:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient:
    """Holds the Anthropic client, the settings and running token totals.

    Pass `client` in tests to use the fake API server; leave it out to use your ANTHROPIC_API_KEY.
    The SDK's own retries are switched off (max_retries=0) because Task 4 adds ours.
    """

    def __init__(self, client: anthropic.Anthropic | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or Settings.from_env()
        self.client = client or anthropic.Anthropic(max_retries=0)
        self.usage = UsageTotals()

    def record_usage(self, response: Any) -> None:
        """Add one response's token usage to the running totals."""
        self.usage.calls += 1
        self.usage.input_tokens += response.usage.input_tokens
        self.usage.output_tokens += response.usage.output_tokens

    def complete(
        self,
        messages: str | list[dict[str, Any]],
        system: str | None = None,
        max_tokens: int | None = None,
    ) -> Completion:
        """Send one request to the Messages API and return the text and token counts (Task 1)."""
        raise NotImplementedError("Task 1: see TASKS.md")
