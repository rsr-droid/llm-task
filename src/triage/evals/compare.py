"""Comparing two triage prompts over repeated runs (Task 15).

Usage: python -m triage.evals.compare --baseline triage_system_v1 --candidate triage_system_v2 --runs 3 --limit 6
"""

from __future__ import annotations

from dataclasses import dataclass

from triage.evals.golden import GoldenCase
from triage.evals.run_evals import build_report, evaluate  # noqa: F401  (used in Task 15; tests patch it here)
from triage.llm import LLMClient


@dataclass
class RunSummary:
    mean: float
    low: float
    high: float


def run_prompt(llm: LLMClient, cases: list[GoldenCase], prompt_name: str, runs: int) -> list[float]:
    """Pass rate of one prompt on the same cases, once per run."""
    raise NotImplementedError("Task 15: see TASKS.md")


def summarise(rates: list[float]) -> RunSummary:
    raise NotImplementedError("Task 15: see TASKS.md")


def is_regression(baseline: list[float], candidate: list[float], threshold: float = 0.05) -> bool:
    """True when the candidate's mean pass rate is more than `threshold` below the baseline's."""
    raise NotImplementedError("Task 15: see TASKS.md")


def format_comparison(name_a: str, rates_a: list[float], name_b: str, rates_b: list[float], threshold: float) -> str:
    raise NotImplementedError("Task 15: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 15: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
