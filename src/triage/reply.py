"""Drafting replies to customers (Task 2)."""

from __future__ import annotations

from triage.llm import LLMClient
from triage.prompts import render_prompt


def draft_reply(llm: LLMClient, message: str, customer_name: str, category: str) -> str:
    """Draft a reply to one customer message using the reply_system and reply_user prompts."""
    # >>> TASK 2
    system = render_prompt("reply_system")
    user = render_prompt("reply_user", customer_name=customer_name, category=category, message=message)
    return llm.complete(user, system=system).text.strip()
    # <<< TASK 2
