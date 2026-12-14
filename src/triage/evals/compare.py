"""Comparing two system prompts on the trajectory eval (Task 15).

Usage: python -m triage.evals.compare [--baseline NAME] [--candidate NAME] [--runs 3] [--limit N] [--threshold 0.1]
"""

from __future__ import annotations

import argparse
import asyncio
from typing import Any, Awaitable, Callable

from triage import runner
from triage.bank import BankData, EscalationLog
from triage.config import Settings
from triage.evals.trajectory import CaseSummary, TrajectoryCase, evaluate_trajectories, load_trajectory_cases
from triage.subagents import build_orchestrator_options
from triage.tools import build_registry


def make_run_case(settings: Settings, prompt_name: str) -> Callable[[str], Awaitable[list[Any]]]:
    """A run_case for Task 12 that runs the orchestrator with this system prompt and a fresh registry each time."""

    # >>> TASK 15
    async def run_case(message: str) -> list[Any]:
        registry = build_registry(BankData.load(), EscalationLog())
        return await runner.run(message, build_orchestrator_options(registry, settings, prompt_name=prompt_name))

    return run_case
    # <<< TASK 15


def pass_rate(summaries: list[CaseSummary]) -> float:
    """Share of all runs, across every case, that passed."""
    # >>> TASK 15
    runs = sum(s.runs for s in summaries)
    if runs == 0:
        raise ValueError("No runs to score")
    return sum(s.passed for s in summaries) / runs
    # <<< TASK 15


async def compare_prompts(
    cases: list[TrajectoryCase], baseline: str, candidate: str, settings: Settings, runs: int = 3
) -> tuple[float, float]:
    """The pass rate of each prompt on the same cases, baseline first."""
    # >>> TASK 15
    rates = []
    for prompt_name in (baseline, candidate):
        rates.append(pass_rate(await evaluate_trajectories(cases, make_run_case(settings, prompt_name), runs)))
    return rates[0], rates[1]
    # <<< TASK 15


def is_regression(baseline_rate: float, candidate_rate: float, threshold: float = 0.1) -> bool:
    # >>> TASK 15
    return candidate_rate < baseline_rate - threshold
    # <<< TASK 15


def format_comparison(
    baseline: str, baseline_rate: float, candidate: str, candidate_rate: float, threshold: float
) -> str:
    # >>> TASK 15
    lines = [f"{baseline}: {baseline_rate:.1%} of runs passing", f"{candidate}: {candidate_rate:.1%} of runs passing"]
    if is_regression(baseline_rate, candidate_rate, threshold):
        lines.append(f"REGRESSION: {candidate} is {(baseline_rate - candidate_rate) * 100:.1f} points below {baseline}")
    else:
        lines.append("No regression")
    return "\n".join(lines)
    # <<< TASK 15


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 15
    parser = argparse.ArgumentParser(description="Compare two orchestrator system prompts on the trajectory eval")
    parser.add_argument("--baseline", default="orchestrator_system")
    parser.add_argument("--candidate", default="orchestrator_system_v2")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--threshold", type=float, default=0.1)
    args = parser.parse_args(argv)
    cases = load_trajectory_cases()[: args.limit]
    a, b = asyncio.run(compare_prompts(cases, args.baseline, args.candidate, Settings.from_env(), args.runs))
    print(format_comparison(args.baseline, a, args.candidate, b, args.threshold))
    return 1 if is_regression(a, b, args.threshold) else 0
    # <<< TASK 15


if __name__ == "__main__":
    raise SystemExit(main())
