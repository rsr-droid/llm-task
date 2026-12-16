"""A multi-turn conversation with ClaudeSDKClient (Task 8), with subagents in Task 9c."""

from __future__ import annotations

import asyncio
from typing import Any, Callable

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

from triage.agent import summarise_run
from triage.config import Settings
from triage.options import build_options
from triage.subagents import build_orchestrator_options, summarise_orchestrator_run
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
        # >>> TASK 8
        self.options = options if options is not None else build_options(registry, settings)
        self.summarise = summarise
        self.client = client if client is not None else ClaudeSDKClient(options=self.options)
        self.turns: list[Any] = []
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

    async def send(self, text: str, timeout: float | None = 120.0) -> Any:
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
        result = self.summarise(messages)
        self.turns.append(result)
        return result
        # <<< TASK 8


def orchestrator_chat(
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
    client: Any = None,
) -> SdkChat:
    """A conversation with the orchestrator, so any turn can hand work to a subagent (Task 9c)."""
    # >>> TASK 9c
    options = build_orchestrator_options(registry, settings, audit_log, subagent_log)
    return SdkChat(registry, settings, client=client, options=options, summarise=summarise_orchestrator_run)
    # <<< TASK 9c
