"""A multi-turn conversation with one agent, using ClaudeSDKClient (Task 8)."""

from __future__ import annotations

import asyncio
from typing import Any

from claude_agent_sdk import ClaudeSDKClient

from triage.agent import RunSummary, summarise_run
from triage.config import Settings
from triage.options import build_options
from triage.tools import ToolRegistry


class SdkChat:
    """Keeps one Agent SDK session open, so each message continues the same conversation.

    Use it as an async context manager:

        async with SdkChat(registry, settings) as chat:
            first = await chat.send("Account: ACC-1002. Why is my card frozen?")
            second = await chat.send("How do I unfreeze it?")
    """

    def __init__(self, registry: ToolRegistry, settings: Settings, client: Any = None) -> None:
        # >>> TASK 8
        self.options = build_options(registry, settings)
        self.client = client if client is not None else ClaudeSDKClient(options=self.options)
        self.turns: list[RunSummary] = []
        # <<< TASK 8

    async def __aenter__(self) -> "SdkChat":
        # >>> TASK 8
        await self.client.connect()
        return self
        # <<< TASK 8

    async def __aexit__(self, *exc_info: Any) -> None:
        # >>> TASK 8
        await self.client.disconnect()
        # <<< TASK 8

    async def send(self, text: str, timeout: float | None = 120.0) -> RunSummary:
        """Send one customer message and return the agent's reply for this turn."""
        # >>> TASK 8
        if not text.strip():
            raise ValueError("Message must not be empty")
        await self.client.query(text)

        async def collect() -> list[Any]:
            return [message async for message in self.client.receive_response()]

        try:
            messages = await asyncio.wait_for(collect(), timeout)
        except asyncio.TimeoutError:
            await self.client.interrupt()
            raise TimeoutError(f"No reply within {timeout} seconds") from None
        result = summarise_run(messages)
        self.turns.append(result)
        return result
        # <<< TASK 8
