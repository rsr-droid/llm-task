"""Checking the judge against human labels (Task 14).

Usage: python -m triage.evals.calibration
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from triage.config import Settings
from triage.evals.judge import judge_reply
from triage.evals.labels import HumanLabel, load_labels


@dataclass
class CalibrationReport:
    n: int
    agreement: float
    kappa: float
    disagreements: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def agreement(a: list[bool], b: list[bool]) -> float:
    """Share of positions where a and b match."""
    # >>> TASK 14
    _check_pair(a, b)
    return sum(x == y for x, y in zip(a, b)) / len(a)
    # <<< TASK 14


def cohens_kappa(a: list[bool], b: list[bool]) -> float:
    """Cohen's kappa for two raters giving pass/fail labels."""
    # >>> TASK 14
    _check_pair(a, b)
    n = len(a)
    observed = agreement(a, b)
    a_true, b_true = sum(a) / n, sum(b) / n
    expected = a_true * b_true + (1 - a_true) * (1 - b_true)
    if expected == 1:
        return 1.0
    return (observed - expected) / (1 - expected)
    # <<< TASK 14


def _check_pair(a: list[bool], b: list[bool]) -> None:
    # >>> TASK 14
    if len(a) != len(b):
        raise ValueError("Label lists must be the same length")
    if not a:
        raise ValueError("Label lists must not be empty")
    # <<< TASK 14


async def calibrate(labels: list[HumanLabel], settings: Settings) -> CalibrationReport:
    """Judge every labelled reply and compare with the human verdicts. Judge errors are excluded and listed."""
    # >>> TASK 14
    judge_labels, human_labels, disagreements, errors = [], [], [], []
    for label in labels:
        verdict = await judge_reply(label.message, label.reply, settings)
        if verdict.error:
            errors.append(label.id)
            continue
        judge_labels.append(verdict.passed)
        human_labels.append(label.human_pass)
        if verdict.passed != label.human_pass:
            disagreements.append(label.id)
    return CalibrationReport(
        n=len(judge_labels),
        agreement=agreement(judge_labels, human_labels),
        kappa=cohens_kappa(judge_labels, human_labels),
        disagreements=disagreements,
        errors=errors,
    )
    # <<< TASK 14


def main() -> int:
    # >>> TASK 14
    report = asyncio.run(calibrate(load_labels(), Settings.from_env()))
    print(f"Labels: {report.n}  Agreement: {report.agreement:.1%}  Kappa: {report.kappa:.2f}")
    print(f"Disagreements: {', '.join(report.disagreements) or 'none'}")
    print(f"Judge errors: {', '.join(report.errors) or 'none'}")
    return 0
    # <<< TASK 14


if __name__ == "__main__":
    raise SystemExit(main())
