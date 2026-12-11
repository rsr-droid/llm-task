"""A support agent built on the Messages API tool-use loop (Task 5)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any
import json

from triage.llm import LLMClient
from triage.tools import ToolRegistry
from triage.prompts import render_prompt

from triage.config import Settings

logger = logging.getLogger(__name__)


@dataclass
class ToolCall:
    name: str
    input: dict[str, Any]
    result: str
    is_error: bool


@dataclass
class AgentResult:
    text: str
    stop_reason: str
    turns: int
    tool_calls: list[ToolCall] = field(default_factory=list)
    messages: list[dict[str, Any]] = field(default_factory=list)


def run_agent(
    llm: LLMClient,
    registry: ToolRegistry,
    user_message: str | None = None,
    *,
    messages: list[dict[str, Any]] | None = None,
    system: str | None = None,
    max_turns: int = 6,
) -> AgentResult:
    """Run the tool-use loop until Claude stops asking for tools or max_turns API calls have been made."""

    # Req 1: build the conversation history.
    # list(...) makes a COPY, so appending to `history` never changes the caller's `messages` list.
    # `messages` lets a caller continue an earlier conversation (Task 9's ChatSession uses this).
    history: list[dict[str, Any]] = list(messages or [])
    if user_message is not None:
        history.append({"role": "user", "content": user_message})

    # Req 2: use the caller's system prompt, or fall back to the agent_system template (Task 2).
    system = system or render_prompt("agent_system")
    # Every tool we run, across all turns, for AgentResult.tool_calls (Req 5).
    tool_calls: list[ToolCall] = []

    # Req 6: at most `max_turns` API calls. `turn` counts calls from 1, so it doubles as AgentResult.turns.
    for turn in range(1, max_turns + 1):
        # Req 2: every request sends the tools, the system prompt, and model/max_tokens from THIS client's settings.
        # The API is stateless, so we send the whole `history` every time, including earlier tool calls and results.
        response = llm.client.messages.create(
            model=llm.settings.model,
            max_tokens=llm.settings.max_tokens,
            system=system,
            tools=registry.definitions(),
            messages=history
        )

        # Req 2: record token usage for every response, not just the last one.
        llm.record_usage(response)

        # Req 5: any stop_reason other than "tool_use" (end_turn, max_tokens, refusal...) means the model is done.
        # Save its reply to history, join its text blocks, and return.
        if response.stop_reason != "tool_use":
            history.append({"role": "assistant", "content": response.content})
            text = "".join(block.text for block in response.content if block.type == "text")
            return AgentResult(text, response.stop_reason or "", turn, tool_calls, history)

        # Req 6: the model still wants tools but this was the last allowed call.
        # Stop WITHOUT running the tools, and report stop_reason="max_turns" with empty text.
        if turn == max_turns:
            logger.warning(f"Agent stopped after {max_turns} turns")
            return AgentResult("", "max_turns", turn, tool_calls, history)

        # Req 3: stop_reason == "tool_use". First append the assistant message with ALL its content
        # (text + tool_use blocks), unchanged; the next request must include the tool_use blocks we're answering.
        history.append({"role": "assistant", "content": response.content})
        results = []

        # Req 3: run every tool_use block, in order. The model may ask for several tools in one turn.
        for block in response.content:
            if block.type != "tool_use":
                continue  # skip text blocks like "Let me check."
            # Req 4: execute_tool never raises; failures come back as (error message, True).
            content, is_error = execute_tool(registry, block.name, block.input)
            tool_calls.append(ToolCall(block.name, block.input, content, is_error))
            # One tool_result per tool_use. tool_use_id must match the block's id so the model can pair them.
            result: dict[str, Any] = {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": content,
                }
            # Req 4: tell the model the tool failed, so it doesn't treat the error text as real data.
            if is_error:
                result["is_error"] = True
            results.append(result)

        # Req 3: ALL tool results go back together in ONE user message, straight after the assistant message.
        # (API rule: every tool_use needs its tool_result in the very next message, or you get a 400.)
        # Then the loop goes round and calls the API again with the results.
        history.append({"role": "user", "content": results})

    # Only reachable if max_turns < 1, because the loop otherwise always returns on its last turn.
    raise AssertionError("unreachable")


def execute_tool(registry: ToolRegistry, name: str, tool_input: dict[str, Any]) -> tuple[str, bool]:
    """Run one tool and return (content for the tool_result, is_error). Never raises."""
    try:
        # Look up the tool by name and call it with the model's arguments.
        # block.input is a dict like {"account_id": "ACC-1001"}, so ** passes it as keyword arguments.
        result = registry.get(name).func(**tool_input)
    except Exception as e:
        # Req 4: ANY failure (unknown tool, wrong arguments, ToolError such as "No account with ID ...")
        # goes back to the model as an error result, instead of crashing the agent.
        logger.warning(f"Tool {name} failed: {e}")
        return str(e), True
    # Req 4: success. tool_result content must be text, so turn the result dict into a JSON string.
    return json.dumps(result), False
