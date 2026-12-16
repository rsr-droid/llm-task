"""Running the agent and summarising what happened (Task 1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import (  # noqa: F401  (for your code)
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from triage import runner  # noqa: F401  (for your code)


@dataclass
class RunSummary:
    text: str
    num_turns: int
    total_cost_usd: float | None
    is_error: bool
    tool_calls: list[str] = field(default_factory=list)


def summarise_run(messages: list[Any]) -> RunSummary:
    """Turn the messages from one run into a RunSummary."""
    tool_calls: list[str] = []
    last_text = ""
    for message in messages:
        if not isinstance(message, AssistantMessage):
            continue
        texts = [block.text for block in message.content if isinstance(block, TextBlock)]
        if texts and not message.parent_tool_use_id:
            last_text = "".join(texts)
        tool_calls += [block.name for block in message.content if isinstance(block, ToolUseBlock)]
    results = [message for message in messages if isinstance(message, ResultMessage)]
    if not results:
        return RunSummary(last_text, 0, None, True, tool_calls)
    final = results[-1]
    text = final.result if final.result is not None else last_text
    return RunSummary(text, final.num_turns, final.total_cost_usd, final.is_error, tool_calls)


async def run_agent(prompt: str, options: ClaudeAgentOptions) -> RunSummary:
    """Run the agent once with runner.run and summarise the run."""
    return summarise_run(await runner.run(prompt, options))