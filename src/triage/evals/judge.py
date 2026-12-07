"""An LLM judge for drafted replies (Task 13)."""

from __future__ import annotations

from pydantic import BaseModel, Field, ValidationError

from triage.llm import LLMClient
from triage.models import JudgeVerdict
from triage.prompts import render_prompt


class JudgeOutput(BaseModel):
    """What the judge model returns."""

    passed: bool
    score: int = Field(ge=1, le=5)
    reasons: str


def judge_reply(llm: LLMClient, message: str, reply: str) -> JudgeVerdict:
    """Grade one reply against the rubric in prompts/judge_rubric.txt. Never raises on bad judge output."""
    # >>> TASK 13
    try:
        response = llm.client.messages.parse(
            model=llm.settings.judge_model,
            max_tokens=512,
            messages=[{"role": "user", "content": render_prompt("judge_rubric", message=message, reply=reply)}],
            output_format=JudgeOutput,
        )
    except ValidationError:
        return JudgeVerdict(passed=False, score=0, reasons="", error="invalid_output")
    llm.record_usage(response)
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        return JudgeVerdict(passed=False, score=0, reasons="", error=f"stop_reason={response.stop_reason}")
    output = response.parsed_output
    return JudgeVerdict(passed=output.passed, score=output.score, reasons=output.reasons)
    # <<< TASK 13
