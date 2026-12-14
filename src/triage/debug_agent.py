"""A colleague's Agent SDK support agent, with bugs (Task 11, optional). See TASKS.md for the bug report."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import (
    ClaudeAgentOptions,
    HookMatcher,
    PermissionResultAllow,
    PermissionResultDeny,
    create_sdk_mcp_server,
    query,
)

from triage.agent import RunSummary, summarise_run
from triage.config import Settings
from triage.options import MAX_BUDGET_USD, MAX_TURNS
from triage.prompts import render_prompt
from triage.sdk_tools import SERVER_NAME, build_sdk_tools, sdk_tool_name
from triage.subagents import build_agent_definitions
from triage.tools import ToolRegistry

READ_TOOLS = ["lookup_account", "get_recent_transactions", "get_card_status"]


def check_escalation(customer_account: str):
    """can_use_tool callback: only allow escalations for the customer's own account."""

    # Bug: the SDK awaits the callback, so it must be async.
    async def check(tool_name: str, input_data: dict[str, Any], context: Any):
        if tool_name == sdk_tool_name("escalate_to_human") and input_data.get("account_id") != customer_account:
            return PermissionResultDeny(
                message=f"You can only escalate the customer's own account, {customer_account}."
            )
        return PermissionResultAllow(updated_input=input_data)

    return check


async def block_vague_escalations(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
    """PreToolUse hook: block escalations without a specific reason."""
    # Bug: a missing reason raised KeyError.
    # Bug: {"decision": "deny"} isn't the PreToolUse output shape, so nothing was blocked.
    reason = input_data.get("tool_input", {}).get("reason")
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "Give a specific reason of at least 10 characters.",
            }
        }
    return {}


def build_debug_options(registry: ToolRegistry, settings: Settings, customer_account: str) -> ClaudeAgentOptions:
    """Read-only tools run freely; escalations go through check_escalation; fraud goes to the investigator."""
    return ClaudeAgentOptions(
        mcp_servers={SERVER_NAME: create_sdk_mcp_server(name=SERVER_NAME, tools=build_sdk_tools(registry))},
        # Bug: tools=[] also removed the Agent tool, so it could never delegate.
        tools=["Agent"],
        # Bug: bare names never match MCP tools, and an auto-approved escalation skips check_escalation.
        allowed_tools=[sdk_tool_name(name) for name in READ_TOOLS] + ["Agent"],
        # Bug: dontAsk denies instead of asking can_use_tool.
        permission_mode="default",
        can_use_tool=check_escalation(customer_account),
        agents=build_agent_definitions(),
        hooks={
            "PreToolUse": [HookMatcher(matcher=sdk_tool_name("escalate_to_human"), hooks=[block_vague_escalations])]
        },
        system_prompt=render_prompt("orchestrator_system"),
        model=settings.model,
        max_turns=MAX_TURNS,
        max_budget_usd=MAX_BUDGET_USD,
        setting_sources=[],
    )


def collect_answer(messages: list[Any]) -> RunSummary:
    """Turn the run's messages into an RunSummary."""
    # Bug: it returned at the first text block, before the result message, so the answer could be cut short
    # and the cost, turns, errors and tool calls were lost. Task 1's summarise_run already does this properly.
    return summarise_run(messages)


async def answer(prompt: str, registry: ToolRegistry, settings: Settings, customer_account: str) -> RunSummary:
    options = build_debug_options(registry, settings, customer_account)
    return collect_answer([message async for message in query(prompt=prompt, options=options)])
