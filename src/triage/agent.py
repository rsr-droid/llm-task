"""A support agent built on the Messages API tool-use loop (Task 5)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

from triage.llm import LLMClient
from triage.prompts import render_prompt
from triage.tools import ToolRegistry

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
    # >>> TASK 5
    history: list[dict[str, Any]] = list(messages or [])
    if user_message is not None:
        history.append({"role": "user", "content": user_message})
    system = system or render_prompt("agent_system")
    tool_calls: list[ToolCall] = []

    for turn in range(1, max_turns + 1):
        response = llm.client.messages.create(
            model=llm.settings.model,
            max_tokens=llm.settings.max_tokens,
            system=system,
            tools=registry.definitions(),
            messages=history,
        )
        llm.record_usage(response)

        if response.stop_reason != "tool_use":
            history.append({"role": "assistant", "content": response.content})
            text = "".join(block.text for block in response.content if block.type == "text")
            return AgentResult(text, response.stop_reason or "", turn, tool_calls, history)

        if turn == max_turns:
            logger.warning(f"Agent stopped after {max_turns} turns")
            return AgentResult("", "max_turns", turn, tool_calls, history)

        history.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            content, is_error = execute_tool(registry, block.name, block.input)
            tool_calls.append(ToolCall(block.name, block.input, content, is_error))
            result: dict[str, Any] = {"type": "tool_result", "tool_use_id": block.id, "content": content}
            if is_error:
                result["is_error"] = True
            results.append(result)
        history.append({"role": "user", "content": results})

    raise AssertionError("unreachable")
    # <<< TASK 5


def execute_tool(registry: ToolRegistry, name: str, tool_input: dict[str, Any]) -> tuple[str, bool]:
    """Run one tool and return (content for the tool_result, is_error). Never raises."""
    # >>> TASK 5
    try:
        result = registry.get(name).func(**tool_input)
    except Exception as error:  # any failure goes back to the model, not up the stack
        logger.warning(f"Tool {name} failed: {error}")
        return str(error), True
    return json.dumps(result), False
    # <<< TASK 5
