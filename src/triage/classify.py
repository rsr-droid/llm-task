"""Triage with structured output from the Agent SDK (Task 4)."""

from __future__ import annotations

from typing import Any, TypeVar

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage  # noqa: F401  (for your code)
from pydantic import BaseModel, ValidationError  # noqa: F401  (for your code)

from triage import runner  # noqa: F401  (for your code)
from triage.config import Settings
from triage.models import TriageOutput, TriageResult  # noqa: F401  (for your code)
from triage.prompts import render_prompt  # noqa: F401  (for your code)

T = TypeVar("T", bound=BaseModel)


def read_structured(messages: list[Any], model: type[T]) -> tuple[T | None, str | None]:
    """The validated structured output of a run, or None and the reason there isn't one."""
    raise NotImplementedError("Task 4: see TASKS.md")


def triage_options(settings: Settings, prompt_name: str = "triage_system_v1") -> ClaudeAgentOptions:
    """Options for one triage call: no tools, nothing waiting for a human, and output_format from TriageOutput."""
    raise NotImplementedError("Task 4: see TASKS.md")


async def triage(
    message_id: str, message: str, settings: Settings, prompt_name: str = "triage_system_v1"
) -> TriageResult:
    """Classify one message. Bad output never raises: it becomes a needs_review result."""
    raise NotImplementedError("Task 4: see TASKS.md")
