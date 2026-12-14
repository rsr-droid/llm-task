"""An LLM judge that is itself an Agent SDK call: structured output and no tools (Task 13)."""

from __future__ import annotations

from claude_agent_sdk import ClaudeAgentOptions
from pydantic import BaseModel, Field

from triage import runner  # noqa: F401  (for your code)
from triage.classify import read_structured  # noqa: F401  (for your code)
from triage.config import Settings
from triage.models import JudgeVerdict
from triage.prompts import render_prompt  # noqa: F401  (for your code)


class JudgeOutput(BaseModel):
    """What the judge model returns."""

    passed: bool
    score: int = Field(ge=1, le=5)
    reasons: str


def judge_options(settings: Settings) -> ClaudeAgentOptions:
    """No tools, nothing waiting for a human, the judge model, and output_format from JudgeOutput."""
    raise NotImplementedError("Task 13: see TASKS.md")


async def judge_reply(message: str, reply: str, settings: Settings) -> JudgeVerdict:
    """Grade one reply against prompts/judge_rubric.txt. Bad judge output never raises: it sets error."""
    raise NotImplementedError("Task 13: see TASKS.md")
