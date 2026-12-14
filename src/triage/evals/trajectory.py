"""Evaluating what an Agent SDK run did (Task 12) and what it said (Task 13).

Usage: python -m triage.evals.trajectory [--runs 3] [--limit N] [--judge]
"""

from __future__ import annotations

import argparse  # noqa: F401  (for your code)
import asyncio  # noqa: F401  (for your code)
import json
from dataclasses import dataclass, field
from functools import partial  # noqa: F401  (for your code)
from pathlib import Path
from typing import Any, Awaitable, Callable

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock  # noqa: F401  (for your code)

from triage.config import DATA_DIR
from triage.models import JudgeVerdict

CASES_PATH = DATA_DIR / "trajectory_cases.jsonl"
SKIPPED_TOOLS = {"StructuredOutput"}
DELEGATION_TOOLS = {"Agent", "Task"}


@dataclass
class TrajectoryCase:
    id: str
    message: str
    expect_escalation: bool
    expect_delegation: str | None = None
    must_use: list[str] = field(default_factory=list)
    must_not_use: list[str] = field(default_factory=list)


@dataclass
class Trajectory:
    tool_calls: list[str]
    delegations: list[str]
    escalations: list[str]
    is_error: bool
    num_turns: int
    total_cost_usd: float | None
    reply: str = ""


@dataclass
class CaseSummary:
    id: str
    runs: int
    passed: int
    problems: dict[str, int] = field(default_factory=dict)
    replies_checked: int = 0
    replies_passed: int = 0
    judge_errors: int = 0


def load_trajectory_cases(path: Path = CASES_PATH) -> list[TrajectoryCase]:
    return [TrajectoryCase(**json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def short_name(tool_name: str) -> str:
    """mcp__bank__lookup_account -> lookup_account; other names stay as they are."""
    return tool_name.split("__")[-1] if tool_name.startswith("mcp__") else tool_name


def summarise_trajectory(messages: list[Any]) -> Trajectory:
    """Which tools ran (main agent and subagents), who was delegated to, and which accounts were escalated."""
    raise NotImplementedError("Task 12: see TASKS.md")


def check_trajectory(case: TrajectoryCase, trajectory: Trajectory) -> list[str]:
    """Every way this run broke the case's expectations, in a fixed order. Empty means it passed."""
    raise NotImplementedError("Task 12: see TASKS.md")


async def evaluate_trajectories(
    cases: list[TrajectoryCase],
    run_case: Callable[[str], Awaitable[list[Any]]],
    runs: int = 1,
    judge: Callable[[str, str], Awaitable[JudgeVerdict]] | None = None,
) -> list[CaseSummary]:
    """Run every case `runs` times with run_case(message), which returns that run's messages.

    With a judge (Task 13), also grade each run's final reply: await judge(message, reply) returns a JudgeVerdict."""
    raise NotImplementedError("Task 12: see TASKS.md")


def format_trajectory_report(summaries: list[CaseSummary]) -> str:
    raise NotImplementedError("Task 12: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    raise NotImplementedError("Task 12: see TASKS.md")


if __name__ == "__main__":
    raise SystemExit(main())
