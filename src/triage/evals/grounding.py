"""Checking that policy answers are supported by the extracts they cite (Task 24).

Usage: python -m triage.evals.grounding [--limit N] [--k 3] [--min-score 0.1]
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from triage.evals.retrieval import RetrievalCase
from triage.llm import LLMClient
from triage.policy_qa import Index, PolicyAnswer, answer_policy_question  # noqa: F401  (tests patch it here)


class ClaimCheck(BaseModel):
    claim: str
    supported: bool


class GroundingOutput(BaseModel):
    """What the judge model returns: every factual claim in the answer, and whether the extracts support it."""

    claims: list[ClaimCheck]


@dataclass
class GroundingVerdict:
    supported: bool
    unsupported: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class GroundingResult:
    id: str
    status: str  # "not_found", "supported", "unsupported" or "error"
    unsupported: list[str] = field(default_factory=list)


def check_grounding(llm: LLMClient, question: str, answer: PolicyAnswer) -> GroundingVerdict:
    """Ask the judge whether every claim in the answer is supported by the extracts it cites. Never raises on bad
    judge output."""
    raise NotImplementedError("Task 24: see TASKS.md")


def evaluate_grounding(
    llm: LLMClient, index: Index, cases: list[RetrievalCase], k: int = 3, min_score: float = 0.3
) -> list[GroundingResult]:
    """Answer each case's question (Task 21) and check every answer that isn't not-found."""
    raise NotImplementedError("Task 24: see TASKS.md")


def build_grounding_report(results: list[GroundingResult]) -> dict[str, Any]:
    raise NotImplementedError("Task 24: see TASKS.md")


def format_grounding_report(report: dict[str, Any]) -> str:
    raise NotImplementedError("Task 24: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 24: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
