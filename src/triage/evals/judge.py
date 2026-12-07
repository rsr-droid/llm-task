"""An LLM judge for drafted replies (Task 13)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from triage.llm import LLMClient
from triage.models import JudgeVerdict


class JudgeOutput(BaseModel):
    """What the judge model returns."""

    passed: bool
    score: int = Field(ge=1, le=5)
    reasons: str


def judge_reply(llm: LLMClient, message: str, reply: str) -> JudgeVerdict:
    """Grade one reply against the rubric in prompts/judge_rubric.txt. Never raises on bad judge output."""
    raise NotImplementedError("Task 13: see TASKS.md")
