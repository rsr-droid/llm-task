"""Drafting replies to customers (Task 2)."""

from __future__ import annotations

from triage.llm import LLMClient


def draft_reply(llm: LLMClient, message: str, customer_name: str, category: str) -> str:
    """Draft a reply to one customer message using the reply_system and reply_user prompts."""
    raise NotImplementedError("Task 2: see TASKS.md")
