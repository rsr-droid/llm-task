"""A multi-turn chat session that keeps the conversation valid between turns (Task 9)."""

from __future__ import annotations

from typing import Any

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
        raise NotImplementedError("Task 9: see TASKS.md")

    def reset(self) -> None:
        raise NotImplementedError("Task 9: see TASKS.md")

    def _trim(self) -> None:
        """Drop the oldest whole exchanges until at most max_messages remain."""
        raise NotImplementedError("Task 9: see TASKS.md")


def _is_fresh_user_turn(message: dict[str, Any]) -> bool:
    raise NotImplementedError("Task 9: see TASKS.md")


def _block_type(block: Any) -> str | None:
    return block.get("type") if isinstance(block, dict) else getattr(block, "type", None)
