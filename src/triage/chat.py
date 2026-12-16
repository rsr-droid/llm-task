"""A multi-turn conversation with ClaudeSDKClient (Task 8), with subagents in Task 9c."""

from __future__ import annotations

import asyncio  # noqa: F401  (for your code)
from typing import Any, Callable

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient  # noqa: F401  (for your code)

from triage.agent import summarise_run
from triage.config import Settings
from triage.options import build_options  # noqa: F401  (for your code)
from triage.subagents import build_orchestrator_options, summarise_orchestrator_run  # noqa: F401  (for your code)
from triage.tools import ToolRegistry


class SdkChat:
    """Keeps one Agent SDK session open, so each message continues the same conversation.

    Use it as an async context manager:

        async with SdkChat(registry, settings) as chat:
            first = await chat.send("Account: ACC-1002. Why is my card frozen?")
            second = await chat.send("How do I unfreeze it?")
    """

    def __init__(
        self,
        registry: ToolRegistry,
        settings: Settings,
        client: Any = None,
        options: ClaudeAgentOptions | None = None,
        summarise: Callable[[list[Any]], Any] = summarise_run,
    ) -> None:
        raise NotImplementedError("Task 8: see TASKS.md")

    async def __aenter__(self) -> "SdkChat":
        raise NotImplementedError("Task 8: see TASKS.md")

    async def __aexit__(self, *exc_info: Any) -> None:
        raise NotImplementedError("Task 8: see TASKS.md")

    async def send(self, text: str, timeout: float | None = 120.0) -> Any:
        """Send one customer message and return the agent's reply for this turn."""
        raise NotImplementedError("Task 8: see TASKS.md")


def orchestrator_chat(
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
    client: Any = None,
) -> SdkChat:
    """A conversation with the orchestrator, so any turn can hand work to a subagent (Task 9c)."""
    raise NotImplementedError("Task 9c: see TASKS.md")
