"""Task 0 (warm-up): a basic agent straight from the Agent SDK docs, with one tool you write yourself."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import (  # noqa: F401  (for your code)
    ClaudeAgentOptions,
    ResultMessage,
    create_sdk_mcp_server,
    tool,
)

from triage import runner  # noqa: F401  (for your code)
from triage.config import Settings

SERVER_NAME = "branches"
TOOL_NAME = "get_opening_hours"

BRANCH_HOURS = {
    "london": "Monday to Friday 9:00 to 17:00, Saturday 9:00 to 13:00, closed Sunday",
    "manchester": "Monday to Friday 9:00 to 17:00, closed at weekends",
    "edinburgh": "Monday to Friday 9:30 to 16:30, Saturday 10:00 to 14:00, closed Sunday",
}

WARMUP_SYSTEM = (
    "You answer questions about Northgate Bank's branch opening hours. Use the opening-hours tool for any "
    "branch you're asked about, and never guess hours. If a branch isn't known, say which branches are."
)


def make_opening_hours_tool() -> Any:
    """Return the get_opening_hours tool, made with the SDK's @tool decorator."""

    raise NotImplementedError("Task 0: see TASKS.md")


def warmup_options(settings: Settings) -> ClaudeAgentOptions:
    """Options for a headless agent whose only tool is get_opening_hours."""
    raise NotImplementedError("Task 0: see TASKS.md")


async def ask(question: str, settings: Settings) -> str:
    """Run the agent on one question and return its final answer."""
    raise NotImplementedError("Task 0: see TASKS.md")
