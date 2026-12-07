"""Run the golden set through triage and report pass rates (Task 12), with optional reply judging (Task 13).

Usage: python -m triage.evals.run_evals [--limit N] [--prompt NAME] [--judge] [--out report.json]
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from triage.evals.golden import GoldenCase
from triage.evals.judge import judge_reply  # noqa: F401  (used in Task 13; tests patch it here)
from triage.llm import LLMClient
from triage.models import TriageResult
from triage.reply import draft_reply  # noqa: F401  (used in Task 13; tests patch it here)

logger = logging.getLogger(__name__)


@dataclass
class CaseResult:
    id: str
    expected_category: str
    actual_category: str | None
    category_ok: bool
    urgency_ok: bool
    escalation_ok: bool
    status: str

    @property
    def passed(self) -> bool:
        return self.category_ok and self.escalation_ok


def check_case(case: GoldenCase, result: TriageResult) -> CaseResult:
    """Deterministic checks for one case. A needs_review result fails every check."""
    raise NotImplementedError("Task 12: see TASKS.md")


def evaluate(llm: LLMClient, cases: list[GoldenCase], prompt_name: str = "triage_system_v1") -> list[CaseResult]:
    raise NotImplementedError("Task 12: see TASKS.md")


def build_report(results: list[CaseResult]) -> dict[str, Any]:
    """Overall and per-category pass rates, urgency accuracy and the IDs of failing cases."""
    raise NotImplementedError("Task 12: see TASKS.md")


def format_report(report: dict[str, Any]) -> str:
    raise NotImplementedError("Task 12: see TASKS.md")


def judge_replies(llm: LLMClient, cases: list[GoldenCase], results: list[CaseResult]) -> dict[str, Any]:
    """Draft a reply for every case, judge it, and return the judge pass rate and error count."""
    raise NotImplementedError("Task 13: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 12: see TASKS.md")
    # TODO(Task 13): see TASKS.md


if __name__ == "__main__":
    raise SystemExit(main())
