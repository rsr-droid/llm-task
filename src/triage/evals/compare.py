"""Comparing two triage prompts over repeated runs (Task 15).

Usage: python -m triage.evals.compare --baseline triage_system_v1 --candidate triage_system_v2 --runs 3 --limit 6
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass

from triage.evals.golden import GoldenCase, load_cases
from triage.evals.run_evals import build_report, evaluate
from triage.llm import LLMClient


@dataclass
class RunSummary:
    mean: float
    low: float
    high: float


def run_prompt(llm: LLMClient, cases: list[GoldenCase], prompt_name: str, runs: int) -> list[float]:
    """Pass rate of one prompt on the same cases, once per run."""
    # >>> TASK 15
    if runs < 1:
        raise ValueError("runs must be at least 1")
    return [build_report(evaluate(llm, cases, prompt_name))["pass_rate"] for _ in range(runs)]
    # <<< TASK 15


def summarise(rates: list[float]) -> RunSummary:
    # >>> TASK 15
    if not rates:
        raise ValueError("No pass rates to summarise")
    return RunSummary(mean=sum(rates) / len(rates), low=min(rates), high=max(rates))
    # <<< TASK 15


def is_regression(baseline: list[float], candidate: list[float], threshold: float = 0.05) -> bool:
    """True when the candidate's mean pass rate is more than `threshold` below the baseline's."""
    # >>> TASK 15
    return summarise(candidate).mean < summarise(baseline).mean - threshold
    # <<< TASK 15


def format_comparison(name_a: str, rates_a: list[float], name_b: str, rates_b: list[float], threshold: float) -> str:
    # >>> TASK 15
    lines = []
    for name, rates in ((name_a, rates_a), (name_b, rates_b)):
        s = summarise(rates)
        lines.append(f"{name}: mean {s.mean:.1%} (min {s.low:.1%}, max {s.high:.1%}) over {len(rates)} runs")
    if is_regression(rates_a, rates_b, threshold):
        gap = (summarise(rates_a).mean - summarise(rates_b).mean) * 100
        lines.append(f"REGRESSION: {name_b} is {gap:.1f} points below {name_a}")
    else:
        lines.append("No regression")
    return "\n".join(lines)
    # <<< TASK 15


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 15
    parser = argparse.ArgumentParser(description="Compare two triage prompts")
    parser.add_argument("--baseline", default="triage_system_v1")
    parser.add_argument("--candidate", default="triage_system_v2")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--threshold", type=float, default=0.05)
    args = parser.parse_args(argv)

    cases = load_cases()[: args.limit]
    llm = LLMClient()
    baseline = run_prompt(llm, cases, args.baseline, args.runs)
    candidate = run_prompt(llm, cases, args.candidate, args.runs)
    print(format_comparison(args.baseline, baseline, args.candidate, candidate, args.threshold))
    return 1 if is_regression(baseline, candidate, args.threshold) else 0
    # <<< TASK 15


if __name__ == "__main__":
    raise SystemExit(main())
