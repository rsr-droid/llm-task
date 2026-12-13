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

# Req 2: cap the loop at 5 API calls.
# Fixes "it seemed to run forever and ran up a bill": the original `while` loop had no limit.
MAX_TURNS = 5


def summarise_account(llm: LLMClient, registry: ToolRegistry, account_id: str) -> str:
    messages: list[dict[str, Any]] = [{"role": "user", "content": SUMMARY_PROMPT.format(account_id=account_id)}]

    # Req 2: at most MAX_TURNS API calls. A `for` loop has the limit built in, unlike the original `while`.
    for _ in range(MAX_TURNS):  # FIXED: was missing the ":" (SyntaxError)
        response = llm.client.messages.create(
            model=llm.settings.model,
            max_tokens=llm.settings.max_tokens,
            tools=registry.definitions(),
            messages=messages,
        )
        # Req 4: record token usage for EVERY response (the original never recorded any).
        llm.record_usage(response)

        # Req 3: any stop reason other than tool_use (end_turn, max_tokens, stop_sequence, refusal...) means
        # Claude is done, so return its text, even if truncated.
        # Bug fix: the original looped on `!= "end_turn"`, so it treated max_tokens etc. as "wants a tool".
        # Bug fix: the original returned `content[0].text`, which fails with AttributeError if the first block
        # isn't text, and misses text in later blocks. Joining every text block fixes both.
        if response.stop_reason != "tool_use":
            return "".join(block.text for block in response.content if block.type == "text")  # FIXED: was `for`

        # Claude wants tools: keep its whole message (text + every tool_use block) in the history.
        messages.append({"role": "assistant", "content": response.content})
        results = []

        # Bug fix: "crashes when Claude asks for two tools at once". The original used next(), which only
        # took the FIRST tool_use block. The others got no tool_result, so the next call failed with a 400.
        # Looping over every block answers every request.
        for block in response.content:
            if block.type != "tool_use":
                continue
            # Bug fix: "when an account doesn't exist, the whole request fails". The original let tool
            # exceptions escape. Now any failure (unknown account, unknown tool, bad arguments) goes back to
            # Claude as an error result, so it can recover.
            try:
                content, is_error = json.dumps(registry.get(block.name).func(**block.input)), False
            except Exception as error:
                content, is_error = str(error), True
            # One tool_result per tool_use, matched by id. is_error tells Claude the tool failed.
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": is_error})

        # Bug fix: "400 error about tool_result blocks". The original put a text block ("Here is the tool
        # result.") BEFORE the tool_result. tool_result blocks must come first, so send only the results.
        messages.append({"role": "user", "content": results})

    # Req 2: hit the cap while Claude still wanted tools.
    return "Summary unavailable: the agent did not finish."  # FIXED: added the full stop the spec requires


# ---------------------------------------------------------------------------------------------------------
# ORIGINAL (buggy) version, kept for comparison. Each bug is marked.
#
# def summarise_account(llm, registry, account_id):
#     messages = [{"role": "user", "content": SUMMARY_PROMPT.format(account_id=account_id)}]
#     response = llm.client.messages.create(...)          # BUG: usage never recorded (Req 4)
#     while response.stop_reason != "end_turn":            # BUG: no turn limit -> can run forever (Req 2)
#                                                          # BUG: max_tokens etc. treated as "wants a tool" (Req 3)
#         block = next(b for b in response.content if b.type == "tool_use")
#                                                          # BUG: only the FIRST tool_use is answered -> 400
#                                                          #      (and StopIteration if there's no tool_use block)
#         result = registry.get(block.name).func(**block.input)
#                                                          # BUG: no try/except -> unknown account crashes everything
#         messages.append({"role": "assistant", "content": response.content})
#         messages.append({
#             "role": "user",
#             "content": [
#                 {"type": "text", "text": "Here is the tool result."},
#                                                          # BUG: text BEFORE tool_result -> 400
#                 {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result)},
#                                                          # BUG: no is_error on failures
#             ],
#         })
#         response = llm.client.messages.create(...)
#     return response.content[0].text                      # BUG: AttributeError if first block isn't text;
#                                                          #      ignores text in later blocks
# ---------------------------------------------------------------------------------------------------------
