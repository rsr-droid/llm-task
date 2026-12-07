"""Account summaries for the support team, written by a colleague (Task 8: fix the reported bugs)."""

from __future__ import annotations

import json
from typing import Any

from triage.llm import LLMClient
from triage.tools import ToolRegistry

SUMMARY_PROMPT = (
    "Summarise this customer's account for a support colleague in three bullet points: who they are, "
    "anything unusual in recent transactions, and whether they need extra care. Account ID: {account_id}"
)
MAX_TURNS = 5


def summarise_account(llm: LLMClient, registry: ToolRegistry, account_id: str) -> str:
    messages: list[dict[str, Any]] = [{"role": "user", "content": SUMMARY_PROMPT.format(account_id=account_id)}]
    for _ in range(MAX_TURNS):
        response = llm.client.messages.create(
            model=llm.settings.model,
            max_tokens=llm.settings.max_tokens,
            tools=registry.definitions(),
            messages=messages,
        )
        llm.record_usage(response)
        if response.stop_reason != "tool_use":
            return "".join(block.text for block in response.content if block.type == "text")
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            try:
                content, is_error = json.dumps(registry.get(block.name).func(**block.input)), False
            except Exception as error:
                content, is_error = str(error), True
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": is_error})
        messages.append({"role": "user", "content": results})
    return "Summary unavailable: the agent did not finish."
