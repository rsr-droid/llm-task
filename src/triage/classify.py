"""Triage with structured output from the Agent SDK (Task 4)."""

from __future__ import annotations

from typing import Any, TypeVar

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage  # noqa: F401  (for your code)
from mcp.types.methods import validate_client_notification
from pydantic import BaseModel, ValidationError  # noqa: F401  (for your code)

from triage import runner  # noqa: F401  (for your code)
from triage.config import Settings
from triage.models import TriageOutput, TriageResult  # noqa: F401  (for your code)
from triage.prompts import render_prompt  # noqa: F401  (for your code)

T = TypeVar("T", bound=BaseModel)


def read_structured(messages: list[Any], model: type[T]) -> tuple[T | None, str | None]:
    """The validated structured output of a run, or None and the reason there isn't one."""
    results = [message for message in messages if isinstance(message, ResultMessage)]
    if not results:
        return None, "no_result"
    final = results[-1]
    if final.subtype == "error_max_structured_output_retries":
        return None, final.subtype
    if final.is_error:
        return None, "is_error"
    if final.structured_output is None:
        return None, "missing_output"
    try:
        return model.model_validate(final.structured_output), None
    except ValidationError:
        return None, "invalid_output"


def triage_options(settings: Settings, prompt_name: str = "triage_system_v1") -> ClaudeAgentOptions:
    """Options for one triage call: no tools, nothing waiting for a human, and output_format from TriageOutput."""
    return ClaudeAgentOptions(
        tools=[],
        allowed_tools=[],
        permission_mode='dontAsk',
        setting_sources=[],
        max_turns=3,
        system_prompt=render_prompt(prompt_name),
        model=settings.model,
        output_format={"type": "json_schema", "schema": TriageOutput.model_json_schema()}
    )


async def triage(
    message_id: str, message: str, settings: Settings, prompt_name: str = "triage_system_v1"
) -> TriageResult:
    """Classify one message. Bad output never raises: it becomes a needs_review result."""
    output, error = read_structured(await runner.run(message, triage_options(settings, prompt_name)), TriageOutput)
    if output is None:
        return TriageResult(message_id=message_id, status="needs_review", review_reason=error)
    return TriageResult(message_id=message_id, status="triaged", **output.model_dump())