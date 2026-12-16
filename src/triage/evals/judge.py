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
    return ClaudeAgentOptions(
        tools=[],
        allowed_tools=[],
        permission_mode="dontAsk",
        setting_sources=[],
        max_turns=3,
        model=settings.judge_model,
        output_format={"type": "json_schema", "schema": JudgeOutput.model_json_schema()},
    )

async def judge_reply(message: str, reply: str, settings: Settings) -> JudgeVerdict:
    """Grade one reply against prompts/judge_rubric.txt. Bad judge output never raises: it sets error."""
    prompt = render_prompt("judge_rubric", message=message, reply=reply)
    output, error = read_structured(await runner.run(prompt, judge_options(settings)), JudgeOutput)
    if output is None:
        return JudgeVerdict(passed=False, score=0.0, reasons="", error=error)
    return JudgeVerdict(passed=output.passed, score=output.score, reasons=output.reasons)


