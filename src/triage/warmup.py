"""Task 0 (warm-up): a basic agent straight from the Agent SDK docs, with one tool you write yourself."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import (  # noqa: F401  (for your code)
    ClaudeAgentOptions,
    ResultMessage,
    create_sdk_mcp_server,
    tool,
)

from pydantic import NonNegativeFloat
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
    @tool(
        TOOL_NAME,
        "Get a Northgate Bank branch's opening hours. Use it whenever a customer asks when a branch is open",
        {"branch": str},
    )
    async def get_opening_hours(args: dict[str, Any]) -> dict[str, Any]:
        branch = str(args.get("branch", "")).strip()
        hours = BRANCH_HOURS.get(branch.lower())
        if hours is None:
            known = ", ".join(name.title() for name in sorted(BRANCH_HOURS))
            return  {
                "content": [
                    {
                        "type": "text",
                        "text": f"Unknown branch: {branch}. Known branches: {known}",
                    }
                ],
                "is_error": True,
                } 
        return {
                "content": [
                    {
                        "type": "text",
                        "text": f"{branch.title()}: {hours}",
                    }
                ],
                }
    return get_opening_hours

def warmup_options(settings: Settings) -> ClaudeAgentOptions:
    """Options for a headless agent whose only tool is get_opening_hours."""
    server = create_sdk_mcp_server(name=SERVER_NAME, version="1.0.0", tools=[make_opening_hours_tool()])
    return ClaudeAgentOptions(
        mcp_servers={SERVER_NAME: server},
        tools=[],
        allowed_tools=[f"mcp__{SERVER_NAME}__{TOOL_NAME}"],
        permission_mode='dontAsk',
        setting_sources=[],
        max_turns=3,
        system_prompt=WARMUP_SYSTEM,
        model=settings.model
    )


async def ask(question: str, settings: Settings) -> str:
    """Run the agent on one question and return its final answer."""
    messages = await runner.run(question, warmup_options(settings))
    results = [m for m in messages if isinstance(m, ResultMessage)]
    if not results or results[-1].is_error or results[-1].result is None:
        raise RuntimeError("The agent run failed")
    return results[-1].result
