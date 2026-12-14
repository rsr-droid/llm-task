"""Approving, denying or changing tool calls with can_use_tool (Task 7)."""

from __future__ import annotations

import dataclasses  # noqa: F401  (for your code)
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
    raise NotImplementedError("Task 7: see TASKS.md")


def build_guarded_options(
    registry: ToolRegistry,
    settings: Settings,
    customer_account: str,
    decisions: list[dict[str, Any]] | None = None,
) -> ClaudeAgentOptions:
    """Task 3's options, changed so that every gated tool call goes through the permission check."""
    raise NotImplementedError("Task 7: see TASKS.md")
