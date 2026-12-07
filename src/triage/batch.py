"""Triaging many messages concurrently with the async client, with a token and cost report (Task 24).

Usage: python -m triage.batch data/messages [--concurrency 5]
"""

from __future__ import annotations

import argparse
import asyncio
import logging
from dataclasses import dataclass, field
from pathlib import Path

import anthropic
from pydantic import ValidationError

from triage.config import PRICES_PER_MTOK, Settings
from triage.models import TriageOutput, TriageResult
from triage.prompts import render_prompt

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
    # >>> TASK 24
    if model not in PRICES_PER_MTOK:
        raise ValueError(f"No price for model {model}")
    price_in, price_out = PRICES_PER_MTOK[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000
    # <<< TASK 24


async def triage_batch(
    client: anthropic.AsyncAnthropic,
    settings: Settings,
    messages: list[tuple[str, str]],
    *,
    max_concurrency: int = 5,
    prompt_name: str = "triage_system_v1",
) -> BatchReport:
    """Triage every (message_id, text), at most max_concurrency at a time. One failure doesn't stop the rest."""
    # >>> TASK 24
    if max_concurrency < 1:
        raise ValueError("max_concurrency must be at least 1")
    semaphore = asyncio.Semaphore(max_concurrency)
    report = BatchReport()
    in_flight = 0
    system = render_prompt(prompt_name)

    async def one(message_id: str, text: str) -> BatchItem:
        nonlocal in_flight
        async with semaphore:
            in_flight += 1
            report.max_in_flight = max(report.max_in_flight, in_flight)
            try:
                response = await client.messages.parse(
                    model=settings.model,
                    max_tokens=settings.max_tokens,
                    system=system,
                    messages=[{"role": "user", "content": text}],
                    output_format=TriageOutput,
                )
            except ValidationError:
                return BatchItem(
                    message_id,
                    TriageResult(message_id=message_id, status="needs_review", review_reason="invalid_output"),
                )
            except anthropic.APIError as error:
                logger.warning(f"Failed {message_id}: {type(error).__name__}")
                return BatchItem(message_id, error=f"{type(error).__name__}: {error}")
            finally:
                in_flight -= 1
        report.input_tokens += response.usage.input_tokens
        report.output_tokens += response.usage.output_tokens
        output = response.parsed_output
        if response.stop_reason != "end_turn" or output is None:
            result = TriageResult(
                message_id=message_id, status="needs_review", review_reason=f"stop_reason={response.stop_reason}"
            )
        else:
            result = TriageResult(message_id=message_id, status="triaged", **output.model_dump())
        return BatchItem(message_id, result)

    report.items = list(await asyncio.gather(*(one(message_id, text) for message_id, text in messages)))
    report.cost_usd = estimate_cost(settings.model, report.input_tokens, report.output_tokens)
    return report
    # <<< TASK 24


def format_batch_report(report: BatchReport) -> str:
    # >>> TASK 24
    done = len(report.items) - report.failed
    return "\n".join(
        [
            f"Triaged {done} of {len(report.items)} messages ({report.failed} failed)",
            f"Tokens: {report.input_tokens} in, {report.output_tokens} out",
            f"Estimated cost: ${report.cost_usd:.4f}",
        ]
    )
    # <<< TASK 24


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 24
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Triage a folder of messages concurrently")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--concurrency", type=int, default=5)
    args = parser.parse_args(argv)
    messages = [(path.stem, path.read_text()) for path in sorted(args.folder.glob("*.txt"))]
    client = anthropic.AsyncAnthropic(max_retries=2)
    report = asyncio.run(triage_batch(client, Settings.from_env(), messages, max_concurrency=args.concurrency))
    print(format_batch_report(report))
    return 0
    # <<< TASK 24


if __name__ == "__main__":
    raise SystemExit(main())
