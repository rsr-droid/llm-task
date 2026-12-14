"""Structured output from an agent that uses tools and subagents (Task 10)."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, Literal

from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, ToolUseBlock
from pydantic import BaseModel

from triage import runner
from triage.classify import read_structured
from triage.config import Settings
from triage.subagents import build_orchestrator_options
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
    # >>> TASK 10
    options = build_orchestrator_options(registry, settings)
    return dataclasses.replace(
        options, output_format={"type": "json_schema", "schema": CaseAssessment.model_json_schema()}
    )
    # <<< TASK 10


def read_assessment(messages: list[Any]) -> AssessmentRun:
    """The validated CaseAssessment, or why there isn't one, and every tool call except StructuredOutput."""
    # >>> TASK 10
    tool_calls = [
        block.name
        for message in messages
        if isinstance(message, AssistantMessage)
        for block in message.content
        if isinstance(block, ToolUseBlock) and block.name != STRUCTURED_OUTPUT_TOOL
    ]
    assessment, error = read_structured(messages, CaseAssessment)
    return AssessmentRun(assessment, error, tool_calls)
    # <<< TASK 10


async def assess_case(prompt: str, registry: ToolRegistry, settings: Settings) -> AssessmentRun:
    # >>> TASK 10
    return read_assessment(await runner.run(prompt, build_assessment_options(registry, settings)))
    # <<< TASK 10
