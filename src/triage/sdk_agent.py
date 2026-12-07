"""The same support agent on the Claude Agent SDK (Tasks 10 and 11)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import (
    ClaudeAgentOptions,
    HookMatcher,
    SdkMcpTool,
)

from triage.config import Settings
from triage.tools import Tool, ToolRegistry

SERVER_NAME = "bank"
MAX_TURNS = 8
MAX_BUDGET_USD = 0.50


@dataclass
class SdkRunResult:
    text: str
    num_turns: int
    total_cost_usd: float | None
    is_error: bool
    tool_calls: list[str] = field(default_factory=list)


def sdk_tool_name(name: str) -> str:
    """The name Claude sees for one of our tools once it's served from the in-process MCP server."""
    raise NotImplementedError("Task 10: see TASKS.md")


def build_sdk_tools(registry: ToolRegistry) -> list[SdkMcpTool[Any]]:
    """Wrap every tool in the registry as an Agent SDK tool."""
    raise NotImplementedError("Task 10: see TASKS.md")


def _wrap(source: Tool) -> SdkMcpTool[Any]:
    raise NotImplementedError("Task 10: see TASKS.md")


def build_options(
    registry: ToolRegistry, settings: Settings, audit_log: list[dict[str, Any]] | None = None
) -> ClaudeAgentOptions:
    """Options for a headless run: only our tools, no built-in tools, no settings files, capped turns and spend."""
    raise NotImplementedError("Task 10: see TASKS.md")


def build_hooks(audit_log: list[dict[str, Any]]) -> dict[str, list[HookMatcher]]:
    """Hooks for build_options: block escalations without a proper reason, and audit every tool call."""
    hooks: dict[str, list[HookMatcher]] = {}
    # TODO(Task 11): see TASKS.md
    return hooks


async def run_sdk_agent(
    prompt: str, registry: ToolRegistry, settings: Settings, audit_log: list[dict[str, Any]] | None = None
) -> SdkRunResult:
    """Run the agent with query() and summarise what happened."""
    raise NotImplementedError("Task 10: see TASKS.md")


def summarise_run(messages: list[Any]) -> SdkRunResult:
    """Turn the messages from query() into an SdkRunResult."""
    raise NotImplementedError("Task 10: see TASKS.md")


async def require_escalation_reason(
    input_data: dict[str, Any], tool_use_id: str | None, context: Any
) -> dict[str, Any]:
    """PreToolUse hook: block an escalation whose reason is shorter than 10 characters."""
    raise NotImplementedError("Task 11: see TASKS.md")


def make_audit_hook(audit_log: list[dict[str, Any]]):
    """PostToolUse hook factory: record every tool call in audit_log."""

    raise NotImplementedError("Task 11: see TASKS.md")
