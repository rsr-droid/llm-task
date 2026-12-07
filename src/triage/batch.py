"""Triaging many messages concurrently with the async client, with a token and cost report (Task 24).

Usage: python -m triage.batch data/messages [--concurrency 5]
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import anthropic

from triage.config import Settings
from triage.models import TriageResult

logger = logging.getLogger(__name__)


@dataclass
class BatchItem:
    message_id: str
    result: TriageResult | None = None
    error: str | None = None


@dataclass
class BatchReport:
    items: list[BatchItem] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    max_in_flight: int = 0

    @property
    def failed(self) -> int:
        return sum(1 for item in self.items if item.error is not None)


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Cost in USD from PRICES_PER_MTOK. An unknown model raises ValueError."""
    raise NotImplementedError("Task 24: see TASKS.md")


async def triage_batch(
    client: anthropic.AsyncAnthropic,
    settings: Settings,
    messages: list[tuple[str, str]],
    *,
    max_concurrency: int = 5,
    prompt_name: str = "triage_system_v1",
) -> BatchReport:
    """Triage every (message_id, text), at most max_concurrency at a time. One failure doesn't stop the rest."""
    raise NotImplementedError("Task 24: see TASKS.md")


def format_batch_report(report: BatchReport) -> str:
    raise NotImplementedError("Task 24: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 24: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
