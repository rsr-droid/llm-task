"""Options for a headless support agent (Task 3), plus its hooks (Task 6)."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import ClaudeAgentOptions, create_sdk_mcp_server  # noqa: F401  (for your code)

from triage.config import Settings
from triage.hooks import build_hooks  # noqa: F401  (for your code)
from triage.prompts import render_prompt  # noqa: F401  (for your code)
from triage.sdk_tools import SERVER_NAME, build_sdk_tools, sdk_tool_name  # noqa: F401  (for your code)
from triage.tools import ToolRegistry

MAX_TURNS = 8
MAX_BUDGET_USD = 0.50


def build_options(
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    prompt_name: str = "agent_system",
) -> ClaudeAgentOptions:
    """Only our tools, nothing waiting for a human, no settings files, and capped turns and spend."""
    raise NotImplementedError("Task 3: see TASKS.md")
