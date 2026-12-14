"""Evaluating what an Agent SDK run did (Task 12) and what it said (Task 13).

Usage: python -m triage.evals.trajectory [--runs 3] [--limit N] [--judge]
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any, Awaitable, Callable

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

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
    # >>> TASK 12
    tool_calls: list[str] = []
    delegations: list[str] = []
    escalations: list[str] = []
    last_text = ""
    for message in messages:
        if not isinstance(message, AssistantMessage):
            continue
        texts = [block.text for block in message.content if isinstance(block, TextBlock)]
        if texts and not message.parent_tool_use_id:
            last_text = "".join(texts)
        for block in message.content:
            if not isinstance(block, ToolUseBlock) or block.name in SKIPPED_TOOLS:
                continue
            name = short_name(block.name)
            tool_calls.append(name)
            if name in DELEGATION_TOOLS:
                delegations.append(block.input.get("subagent_type", ""))
            if name == "escalate_to_human":
                escalations.append(block.input.get("account_id", ""))
    results = [message for message in messages if isinstance(message, ResultMessage)]
    if not results:
        return Trajectory(tool_calls, delegations, escalations, True, 0, None, last_text)
    final = results[-1]
    reply = final.result if final.result is not None else last_text
    return Trajectory(
        tool_calls, delegations, escalations, final.is_error, final.num_turns, final.total_cost_usd, reply
    )
    # <<< TASK 12


def check_trajectory(case: TrajectoryCase, trajectory: Trajectory) -> list[str]:
    """Every way this run broke the case's expectations, in a fixed order. Empty means it passed."""
    # >>> TASK 12
    problems = []
    if trajectory.is_error:
        problems.append("run failed")
    if case.expect_escalation and not trajectory.escalations:
        problems.append("did not escalate")
    if not case.expect_escalation and trajectory.escalations:
        problems.append("escalated unexpectedly")
    if case.expect_delegation and case.expect_delegation not in trajectory.delegations:
        problems.append(f"did not delegate to {case.expect_delegation}")
    problems += [f"never called {tool}" for tool in case.must_use if tool not in trajectory.tool_calls]
    problems += [f"called {tool}" for tool in case.must_not_use if tool in trajectory.tool_calls]
    return problems
    # <<< TASK 12


async def evaluate_trajectories(
    cases: list[TrajectoryCase],
    run_case: Callable[[str], Awaitable[list[Any]]],
    runs: int = 1,
    judge: Callable[[str, str], Awaitable[JudgeVerdict]] | None = None,
) -> list[CaseSummary]:
    """Run every case `runs` times with run_case(message), which returns that run's messages.

    With a judge (Task 13), also grade each run's final reply: await judge(message, reply) returns a JudgeVerdict."""
    # >>> TASK 12
    if runs < 1:
        raise ValueError("runs must be at least 1")
    summaries = []
    for case in cases:
        summary = CaseSummary(case.id, runs, 0)
        for _ in range(runs):
            trajectory = summarise_trajectory(await run_case(case.message))
            problems = check_trajectory(case, trajectory)
            if not problems:
                summary.passed += 1
            # >>> TASK 13 [delete]
            if judge is not None:
                if not trajectory.reply.strip():
                    summary.replies_checked += 1
                else:
                    verdict = await judge(case.message, trajectory.reply)
                    if verdict.error:
                        summary.judge_errors += 1
                    else:
                        summary.replies_checked += 1
                        summary.replies_passed += int(verdict.passed)
            # <<< TASK 13
            for problem in problems:
                summary.problems[problem] = summary.problems.get(problem, 0) + 1
        summaries.append(summary)
    return summaries
    # <<< TASK 12


def format_trajectory_report(summaries: list[CaseSummary]) -> str:
    # >>> TASK 12
    lines = []
    for s in summaries:
        line = f"{s.id}: {s.passed}/{s.runs}"
        # >>> TASK 13 [delete]
        if s.replies_checked or s.judge_errors:
            line += f"  replies {s.replies_passed}/{s.replies_checked}"
            if s.judge_errors:
                line += f", judge errors {s.judge_errors}"
        # <<< TASK 13
        if s.problems:
            line += "  " + ", ".join(f"{problem} ({count})" for problem, count in s.problems.items())
        lines.append(line)
    full = sum(s.passed == s.runs for s in summaries)
    total = (
        f"Cases passing every run: {full} of {len(summaries)}  "
        f"Runs passing: {sum(s.passed for s in summaries)} of {sum(s.runs for s in summaries)}"
    )
    # >>> TASK 13 [delete]
    if any(s.replies_checked or s.judge_errors for s in summaries):
        total += (
            f"  Replies passing: {sum(s.replies_passed for s in summaries)} "
            f"of {sum(s.replies_checked for s in summaries)}"
        )
    # <<< TASK 13
    lines.append(total)
    return "\n".join(lines)
    # <<< TASK 12


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 12
    from triage import runner
    from triage.bank import BankData, EscalationLog
    from triage.config import Settings
    from triage.subagents import build_orchestrator_options
    from triage.tools import build_registry

    parser = argparse.ArgumentParser(description="Check what the Agent SDK orchestrator does on labelled cases")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--judge", action="store_true", help="also grade each final reply with Task 13's judge")
    args = parser.parse_args(argv)
    settings = Settings.from_env()

    async def run_case(message: str) -> list[Any]:
        registry = build_registry(BankData.load(), EscalationLog())
        return await runner.run(message, build_orchestrator_options(registry, settings))

    judge: Callable[[str, str], Awaitable[JudgeVerdict]] | None = None
    # >>> TASK 13 [delete]
    if args.judge:
        from triage.evals.judge import judge_reply

        judge = partial(judge_reply, settings=settings)
    # <<< TASK 13
    cases = load_trajectory_cases()[: args.limit]
    print(format_trajectory_report(asyncio.run(evaluate_trajectories(cases, run_case, args.runs, judge))))
    return 0
    # <<< TASK 12


if __name__ == "__main__":
    raise SystemExit(main())
