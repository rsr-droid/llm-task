"""A multi-turn chat session that keeps the conversation valid between turns (Task 9)."""

from __future__ import annotations

from typing import Any

from triage.agent import run_agent
from triage.llm import LLMClient
from triage.tools import ToolRegistry


class ChatSession:
    def __init__(self, llm: LLMClient, registry: ToolRegistry, max_messages: int = 20) -> None:
        self.llm = llm
        self.registry = registry
        self.max_messages = max_messages
        self.messages: list[dict[str, Any]] = []

    def send(self, text: str) -> str:
        """Send one customer message, keeping the whole conversation, and return the agent's reply."""
        # >>> TASK 9
        result = run_agent(self.llm, self.registry, text, messages=self.messages)
        self.messages = result.messages
        self._trim()
        return result.text
        # <<< TASK 9

    def reset(self) -> None:
        # >>> TASK 9
        self.messages = []
        # <<< TASK 9

    def _trim(self) -> None:
        """Drop the oldest whole exchanges until at most max_messages remain."""
        # >>> TASK 9
        while len(self.messages) > self.max_messages:
            # Drop the first message, then keep dropping until the history starts with a fresh user turn
            # (plain text, not tool results), so no tool_use is ever separated from its tool_result.
            self.messages = self.messages[1:]
            while self.messages and not _is_fresh_user_turn(self.messages[0]):
                self.messages = self.messages[1:]
        # <<< TASK 9


def _is_fresh_user_turn(message: dict[str, Any]) -> bool:
    # >>> TASK 9
    if message["role"] != "user":
        return False
    content = message["content"]
    if isinstance(content, str):
        return True
    return not any(_block_type(block) == "tool_result" for block in content)
    # <<< TASK 9


def _block_type(block: Any) -> str | None:
    return block.get("type") if isinstance(block, dict) else getattr(block, "type", None)
