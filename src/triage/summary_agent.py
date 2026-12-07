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


def summarise_account(llm: LLMClient, registry: ToolRegistry, account_id: str) -> str:
    messages: list[dict[str, Any]] = [{"role": "user", "content": SUMMARY_PROMPT.format(account_id=account_id)}]
    response = llm.client.messages.create(
        model=llm.settings.model,
        max_tokens=llm.settings.max_tokens,
        tools=registry.definitions(),
        messages=messages,
    )
    while response.stop_reason != "end_turn":
        block = next(b for b in response.content if b.type == "tool_use")
        result = registry.get(block.name).func(**block.input)
        messages.append({"role": "assistant", "content": response.content})
        messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Here is the tool result."},
                    {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result)},
                ],
            }
        )
        response = llm.client.messages.create(
            model=llm.settings.model,
            max_tokens=llm.settings.max_tokens,
            tools=registry.definitions(),
            messages=messages,
        )
    return response.content[0].text
