"""A support agent built on the Messages API tool-use loop (Task 5)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from triage.llm import LLMClient
from triage.tools import ToolRegistry

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    name: str
    input: dict[str, Any]
    result: str
    is_error: bool


@dataclass
class AgentResult:
    text: str
    stop_reason: str
    turns: int
    tool_calls: list[ToolCall] = field(default_factory=list)
    messages: list[dict[str, Any]] = field(default_factory=list)


def run_agent(
    llm: LLMClient,
    registry: ToolRegistry,
    user_message: str | None = None,
    *,
    messages: list[dict[str, Any]] | None = None,
    system: str | None = None,
    max_turns: int = 6,
) -> AgentResult:
    """Run the tool-use loop until Claude stops asking for tools or max_turns API calls have been made."""
    raise NotImplementedError("Task 5: see TASKS.md")


def execute_tool(registry: ToolRegistry, name: str, tool_input: dict[str, Any]) -> tuple[str, bool]:
    """Run one tool and return (content for the tool_result, is_error). Never raises."""
    raise NotImplementedError("Task 5: see TASKS.md")
