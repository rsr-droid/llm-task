"""A multi-turn conversation with one agent, using ClaudeSDKClient (Task 8)."""

from __future__ import annotations

import asyncio  # noqa: F401  (for your code)
from typing import Any

from claude_agent_sdk import ClaudeSDKClient  # noqa: F401  (for your code)

from triage.agent import RunSummary, summarise_run  # noqa: F401  (for your code)
from triage.config import Settings
from triage.options import build_options  # noqa: F401  (for your code)
from triage.tools import ToolRegistry


class SdkChat:
    """Keeps one Agent SDK session open, so each message continues the same conversation.

    Use it as an async context manager:

        async with SdkChat(registry, settings) as chat:
            first = await chat.send("Account: ACC-1002. Why is my card frozen?")
            second = await chat.send("How do I unfreeze it?")
    """

    def __init__(self, registry: ToolRegistry, settings: Settings, client: Any = None) -> None:
        raise NotImplementedError("Task 8: see TASKS.md")

    async def __aenter__(self) -> "SdkChat":
        raise NotImplementedError("Task 8: see TASKS.md")

    async def __aexit__(self, *exc_info: Any) -> None:
        raise NotImplementedError("Task 8: see TASKS.md")

    async def send(self, text: str, timeout: float | None = 120.0) -> RunSummary:
        """Send one customer message and return the agent's reply for this turn."""
        raise NotImplementedError("Task 8: see TASKS.md")
