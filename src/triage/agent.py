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
    raise NotImplementedError("Task 1: see TASKS.md")


async def run_agent(prompt: str, options: ClaudeAgentOptions) -> RunSummary:
    """Run the agent once with runner.run and summarise the run."""
    raise NotImplementedError("Task 1: see TASKS.md")
