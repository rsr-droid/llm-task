"""Approving, denying or changing tool calls with can_use_tool (Task 7)."""

from __future__ import annotations

import dataclasses  # noqa: F401  (for your code)
from re import T
from typing import Any

from claude_agent_sdk import (  # noqa: F401  (for your code)
    ClaudeAgentOptions,
    PermissionResultAllow,
    PermissionResultDeny,
)

from triage.config import Settings
from triage.options import build_options  # noqa: F401  (for your code)
from triage.sdk_tools import sdk_tool_name  # noqa: F401  (for your code)
from triage.tools import ToolRegistry

GATED_TOOLS = ["lookup_account", "get_recent_transactions", "get_card_status", "escalate_to_human"]
MAX_TRANSACTIONS = 20


def make_permission_check(customer_account: str, decisions: list[dict[str, Any]] | None = None):
    """Return a can_use_tool callback that keeps the agent on the customer's own account."""
    log = decisions if decisions is not None else []
    
    async def check(tool_name: str, input_data: dict[str, Any], context: Any):
        account = input_data.get("account_id")
        if account is not None and customer_account != account:
            log.append({"tool": tool_name, "decision": "deny"})
            return PermissionResultDeny(
                message=f"You can only use tools on the customer's own account, {customer_account}."
                )
        if tool_name == sdk_tool_name("get_recent_transactions") and input_data.get("limit", 5) > MAX_TRANSACTIONS:
            log.append({"tool": tool_name, "decision": "allow_changed"})
            return PermissionResultAllow(updated_input={**input_data, "limit": MAX_TRANSACTIONS})
        log.append({"tool": tool_name, "decision": "allow"})
        return PermissionResultAllow(updated_input=input_data)

    return check
        


def build_guarded_options(
    registry: ToolRegistry,
    settings: Settings,
    customer_account: str,
    decisions: list[dict[str, Any]] | None = None,
) -> ClaudeAgentOptions:
    """Task 3's options, changed so that every gated tool call goes through the permission check."""
    options = build_options(registry, settings)
    gated = {sdk_tool_name(name) for name in GATED_TOOLS}
    return dataclasses.replace(
        options,
        allowed_tools=[name for name in options.allowed_tools if name not in gated],
        permission_mode="default",
        can_use_tool=make_permission_check(customer_account, decisions),
    )
