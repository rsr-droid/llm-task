"""The orchestrator and its subagents on the Claude Agent SDK (Task 24)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import (  # noqa: F401  (for your code)
    AgentDefinition,
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    ToolUseBlock,
    query,
)

from triage.config import Settings
from triage.prompts import render_prompt  # noqa: F401  (for your code)
from triage.sdk_agent import build_options, sdk_tool_name, summarise_run  # noqa: F401  (for your code)
from triage.subagents import SUBAGENTS, SubagentSpec  # noqa: F401  (for your code)
from triage.tools import ToolRegistry

AGENT_TOOL = "Agent"
SUBAGENT_MODEL = "haiku"


@dataclass
class SdkOrchestratorResult:
    text: str
    num_turns: int
    total_cost_usd: float | None
    is_error: bool
    delegations: list[str] = field(default_factory=list)
    subagent_tool_calls: list[str] = field(default_factory=list)


def build_agent_definitions(specs: list[SubagentSpec] | None = None) -> dict[str, AgentDefinition]:
    """One AgentDefinition per spec, keyed by the spec's name."""
    raise NotImplementedError("Task 24: see TASKS.md")


def make_subagent_stop_hook(subagent_log: list[dict[str, Any]]):
    """SubagentStop hook factory: record which subagent finished and its final message."""

    raise NotImplementedError("Task 24: see TASKS.md")


def build_orchestrator_options(
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
) -> ClaudeAgentOptions:
    """Task 10's options, plus the subagents, the Agent tool to call them, and a SubagentStop hook."""
    raise NotImplementedError("Task 24: see TASKS.md")


def summarise_orchestrator_run(messages: list[Any]) -> SdkOrchestratorResult:
    """Task 10's summary, plus which subagents the main agent called and which tools they used."""
    raise NotImplementedError("Task 24: see TASKS.md")


async def run_sdk_orchestrator(
    prompt: str,
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
) -> SdkOrchestratorResult:
    raise NotImplementedError("Task 24: see TASKS.md")
