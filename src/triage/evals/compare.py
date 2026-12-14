"""Comparing two system prompts on the trajectory eval (Task 15).

Usage: python -m triage.evals.compare [--baseline NAME] [--candidate NAME] [--runs 3] [--limit N] [--threshold 0.1]
"""

from __future__ import annotations

import argparse  # noqa: F401  (for your code)
import asyncio  # noqa: F401  (for your code)
from typing import Any, Awaitable, Callable

from triage import runner  # noqa: F401  (for your code)
from triage.bank import BankData, EscalationLog  # noqa: F401  (for your code)
from triage.config import Settings
from triage.evals.trajectory import (  # noqa: F401  (for your code)
    CaseSummary,
    TrajectoryCase,
    evaluate_trajectories,
    load_trajectory_cases,
)
from triage.subagents import build_orchestrator_options  # noqa: F401  (for your code)
from triage.tools import build_registry  # noqa: F401  (for your code)


def make_run_case(settings: Settings, prompt_name: str) -> Callable[[str], Awaitable[list[Any]]]:
    """A run_case for Task 12 that runs the orchestrator with this system prompt and a fresh registry each time."""

    raise NotImplementedError("Task 15: see TASKS.md")


def pass_rate(summaries: list[CaseSummary]) -> float:
    """Share of all runs, across every case, that passed."""
    raise NotImplementedError("Task 15: see TASKS.md")


async def compare_prompts(
    cases: list[TrajectoryCase], baseline: str, candidate: str, settings: Settings, runs: int = 3
) -> tuple[float, float]:
    """The pass rate of each prompt on the same cases, baseline first."""
    raise NotImplementedError("Task 15: see TASKS.md")


def is_regression(baseline_rate: float, candidate_rate: float, threshold: float = 0.1) -> bool:
    raise NotImplementedError("Task 15: see TASKS.md")


def format_comparison(
    baseline: str, baseline_rate: float, candidate: str, candidate_rate: float, threshold: float
) -> str:
    raise NotImplementedError("Task 15: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 15: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
