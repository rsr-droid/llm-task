"""The same support agent on the Claude Agent SDK (Tasks 10 and 11)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    ResultMessage,
    SdkMcpTool,
    TextBlock,
    ToolUseBlock,
    create_sdk_mcp_server,
    query,
    tool,
)

from triage.config import Settings
from triage.prompts import render_prompt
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
    # >>> TASK 10
    return f"mcp__{SERVER_NAME}__{name}"
    # <<< TASK 10


def build_sdk_tools(registry: ToolRegistry) -> list[SdkMcpTool[Any]]:
    """Wrap every tool in the registry as an Agent SDK tool."""
    # >>> TASK 10
    return [_wrap(registry.get(name)) for name in registry.names()]
    # <<< TASK 10


def _wrap(source: Tool) -> SdkMcpTool[Any]:
    # >>> TASK 10
    @tool(source.name, source.description, source.input_schema)
    async def handler(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = source.func(**args)
        except Exception as error:
            return {"content": [{"type": "text", "text": str(error)}], "is_error": True}
        return {"content": [{"type": "text", "text": json.dumps(result)}]}

    return handler
    # <<< TASK 10


def build_options(
    registry: ToolRegistry, settings: Settings, audit_log: list[dict[str, Any]] | None = None
) -> ClaudeAgentOptions:
    """Options for a headless run: only our tools, no built-in tools, no settings files, capped turns and spend."""
    # >>> TASK 10
    server = create_sdk_mcp_server(SERVER_NAME, tools=build_sdk_tools(registry))
    options = ClaudeAgentOptions(
        system_prompt=render_prompt("agent_system"),
        model=settings.model,
        mcp_servers={SERVER_NAME: server},
        tools=[],
        allowed_tools=[sdk_tool_name(name) for name in registry.names()],
        permission_mode="dontAsk",
        setting_sources=[],
        max_turns=MAX_TURNS,
        max_budget_usd=MAX_BUDGET_USD,
        hooks=build_hooks(audit_log if audit_log is not None else []),
    )
    return options
    # <<< TASK 10


def build_hooks(audit_log: list[dict[str, Any]]) -> dict[str, list[HookMatcher]]:
    """Hooks for build_options: block escalations without a proper reason, and audit every tool call."""
    hooks: dict[str, list[HookMatcher]] = {}
    # >>> TASK 11 [delete]
    hooks = {
        "PreToolUse": [HookMatcher(matcher=sdk_tool_name("escalate_to_human"), hooks=[require_escalation_reason])],
        "PostToolUse": [HookMatcher(hooks=[make_audit_hook(audit_log)])],
    }
    # <<< TASK 11
    return hooks


async def run_sdk_agent(
    prompt: str, registry: ToolRegistry, settings: Settings, audit_log: list[dict[str, Any]] | None = None
) -> SdkRunResult:
    """Run the agent with query() and summarise what happened."""
    # >>> TASK 10
    messages = [message async for message in query(prompt=prompt, options=build_options(registry, settings, audit_log))]
    return summarise_run(messages)
    # <<< TASK 10


def summarise_run(messages: list[Any]) -> SdkRunResult:
    """Turn the messages from query() into an SdkRunResult."""
    # >>> TASK 10
    tool_calls: list[str] = []
    last_text = ""
    for message in messages:
        if isinstance(message, AssistantMessage):
            texts = [block.text for block in message.content if isinstance(block, TextBlock)]
            if texts:
                last_text = "".join(texts)
            tool_calls += [block.name for block in message.content if isinstance(block, ToolUseBlock)]
    results = [message for message in messages if isinstance(message, ResultMessage)]
    if not results:
        return SdkRunResult(text=last_text, num_turns=0, total_cost_usd=None, is_error=True, tool_calls=tool_calls)
    final = results[-1]
    return SdkRunResult(
        text=final.result if final.result is not None else last_text,
        num_turns=final.num_turns,
        total_cost_usd=final.total_cost_usd,
        is_error=final.is_error,
        tool_calls=tool_calls,
    )
    # <<< TASK 10


async def require_escalation_reason(
    input_data: dict[str, Any], tool_use_id: str | None, context: Any
) -> dict[str, Any]:
    """PreToolUse hook: block an escalation whose reason is shorter than 10 characters."""
    # >>> TASK 11
    reason = str(input_data.get("tool_input", {}).get("reason", "")).strip()
    if len(reason) < 10:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "Escalations need a specific reason of at least 10 characters.",
            }
        }
    return {}
    # <<< TASK 11


def make_audit_hook(audit_log: list[dict[str, Any]]):
    """PostToolUse hook factory: record every tool call in audit_log."""

    # >>> TASK 11
    async def audit(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
        audit_log.append({"tool": input_data.get("tool_name"), "input": input_data.get("tool_input")})
        return {}

    return audit
    # <<< TASK 11
