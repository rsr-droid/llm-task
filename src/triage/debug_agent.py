"""A colleague's Agent SDK support agent, with bugs (Task 11, optional). See TASKS.md for the bug report."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    PermissionResultAllow,
    PermissionResultDeny,
    TextBlock,
    create_sdk_mcp_server,
    query,
)

from triage.agent import RunSummary
from triage.config import Settings
from triage.options import MAX_BUDGET_USD, MAX_TURNS
from triage.prompts import render_prompt
from triage.sdk_tools import SERVER_NAME, build_sdk_tools, sdk_tool_name
from triage.subagents import build_agent_definitions
from triage.tools import ToolRegistry

READ_TOOLS = ["lookup_account", "get_recent_transactions", "get_card_status"]


def check_escalation(customer_account: str):
    """can_use_tool callback: only allow escalations for the customer's own account."""

    def check(tool_name: str, input_data: dict[str, Any], context: Any):
        if tool_name == sdk_tool_name("escalate_to_human") and input_data.get("account_id") != customer_account:
            return PermissionResultDeny(
                message=f"You can only escalate the customer's own account, {customer_account}."
            )
        return PermissionResultAllow(updated_input=input_data)

    return check


async def block_vague_escalations(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
    """PreToolUse hook: block escalations without a specific reason."""
    reason = input_data["tool_input"]["reason"]
    if len(reason.strip()) < 10:
        return {"decision": "deny", "reason": "Give a specific reason of at least 10 characters."}
    return {}


def build_debug_options(registry: ToolRegistry, settings: Settings, customer_account: str) -> ClaudeAgentOptions:
    """Read-only tools run freely; escalations go through check_escalation; fraud goes to the investigator."""
    return ClaudeAgentOptions(
        mcp_servers={SERVER_NAME: create_sdk_mcp_server(name=SERVER_NAME, tools=build_sdk_tools(registry))},
        tools=[],
        allowed_tools=READ_TOOLS + ["escalate_to_human"],
        permission_mode="dontAsk",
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
    text = ""
    for message in messages:
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    text = block.text
                    return RunSummary(text=text, num_turns=0, total_cost_usd=None, is_error=False)
    return RunSummary(text=text, num_turns=0, total_cost_usd=None, is_error=True)


async def answer(prompt: str, registry: ToolRegistry, settings: Settings, customer_account: str) -> RunSummary:
    options = build_debug_options(registry, settings, customer_account)
    return collect_answer([message async for message in query(prompt=prompt, options=options)])
