"""Structured output from an agent that uses tools and subagents (Task 10)."""

from __future__ import annotations

import dataclasses  # noqa: F401  (for your code)
from dataclasses import dataclass, field
from typing import Any, Literal

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ToolUseBlock  # noqa: F401  (for your code)
from pydantic import BaseModel

from triage import runner  # noqa: F401  (for your code)
from triage.classify import read_structured  # noqa: F401  (for your code)
from triage.config import Settings
from triage.subagents import build_orchestrator_options  # noqa: F401  (for your code)
from triage.tools import ToolRegistry

STRUCTURED_OUTPUT_TOOL = "StructuredOutput"


class CaseAssessment(BaseModel):
    """What the agent must return after investigating a message."""

    category: Literal["fraud", "card_issue", "payments", "account_access", "complaint", "general_enquiry"]
    account_id: str | None
    suspicious_payments: list[str]
    recommended_action: Literal["reply", "escalate", "needs_review"]
    summary: str


@dataclass
class AssessmentRun:
    assessment: CaseAssessment | None
    error: str | None = None
    tool_calls: list[str] = field(default_factory=list)


def build_assessment_options(registry: ToolRegistry, settings: Settings) -> ClaudeAgentOptions:
    """Task 9's orchestrator options, plus an output_format built from CaseAssessment."""
    raise NotImplementedError("Task 10: see TASKS.md")


def read_assessment(messages: list[Any]) -> AssessmentRun:
    """The validated CaseAssessment, or why there isn't one, and every tool call except StructuredOutput."""
    raise NotImplementedError("Task 10: see TASKS.md")


async def assess_case(prompt: str, registry: ToolRegistry, settings: Settings) -> AssessmentRun:
    raise NotImplementedError("Task 10: see TASKS.md")
