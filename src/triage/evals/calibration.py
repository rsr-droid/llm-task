"""Checking the judge against human labels (Task 14).

Usage: python -m triage.evals.calibration
"""

from __future__ import annotations

from dataclasses import dataclass, field

from triage.evals.golden import HumanLabel
from triage.evals.judge import judge_reply  # noqa: F401  (used in Task 14; tests patch it here)
from triage.llm import LLMClient


@dataclass
class CalibrationReport:
    n: int
    agreement: float
    kappa: float
    disagreements: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def agreement(a: list[bool], b: list[bool]) -> float:
    """Share of positions where a and b match."""
    raise NotImplementedError("Task 14: see TASKS.md")


def cohens_kappa(a: list[bool], b: list[bool]) -> float:
    """Cohen's kappa for two raters giving pass/fail labels."""
    raise NotImplementedError("Task 14: see TASKS.md")


def _check_pair(a: list[bool], b: list[bool]) -> None:
    raise NotImplementedError("Task 14: see TASKS.md")


def calibrate(llm: LLMClient, labels: list[HumanLabel]) -> CalibrationReport:
    """Judge every labelled reply and compare with the human verdicts. Judge errors are excluded and listed."""
    raise NotImplementedError("Task 14: see TASKS.md")


def main() -> int:
    raise NotImplementedError("Task 14: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
