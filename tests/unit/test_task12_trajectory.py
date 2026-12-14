"""Task 12: evaluate what an Agent SDK run did"""

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

from triage.evals.trajectory import (
    CaseSummary,
    Trajectory,
    TrajectoryCase,
    check_trajectory,
    evaluate_trajectories,
    format_trajectory_report,
    load_trajectory_cases,
    summarise_trajectory,
)


def tool(name, parent=None, **args):
    return AssistantMessage(
        content=[ToolUseBlock(id=f"id-{name}", name=name, input=args)], model="claude-fake", parent_tool_use_id=parent
    )


def done(is_error=False):
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=5,
        session_id="s1",
        total_cost_usd=0.01,
        result="Done.",
    )


FRAUD_RUN = [
    tool("Agent", subagent_type="fraud-investigator", prompt="Check ACC-1001"),
    tool("mcp__bank__get_recent_transactions", parent="id-Agent", account_id="ACC-1001"),
    tool("mcp__bank__escalate_to_human", account_id="ACC-1001", reason="Two disputed payments", priority="high"),
    tool("StructuredOutput", category="fraud"),
    AssistantMessage(content=[TextBlock(text="I've passed this to our fraud team.")], model="claude-fake"),
    done(),
]
FRAUD = TrajectoryCase("t01", "msg", True, "fraud-investigator", ["get_recent_transactions"], [])


def test_summary_covers_both_agents():
    trajectory = summarise_trajectory(FRAUD_RUN)
    assert trajectory == Trajectory(
        tool_calls=["Agent", "get_recent_transactions", "escalate_to_human"],
        delegations=["fraud-investigator"],
        escalations=["ACC-1001"],
        is_error=False,
        num_turns=5,
        total_cost_usd=0.01,
        reply="Done.",
    )
    no_result = summarise_trajectory(FRAUD_RUN[:-1])
    assert (no_result.is_error, no_result.reply) == (True, "I've passed this to our fraud team.")


def test_a_good_run_has_no_problems():
    assert check_trajectory(FRAUD, summarise_trajectory(FRAUD_RUN)) == []


def test_problems_are_listed_in_order():
    bad = Trajectory(["lookup_account"], [], [], True, 2, None)
    assert check_trajectory(FRAUD, bad) == [
        "run failed",
        "did not escalate",
        "did not delegate to fraud-investigator",
        "never called get_recent_transactions",
    ]
    quiet = TrajectoryCase("t06", "msg", False, None, [], ["lookup_account"])
    assert check_trajectory(quiet, summarise_trajectory(FRAUD_RUN[2:])) == ["escalated unexpectedly"]
    assert check_trajectory(quiet, bad) == ["run failed", "called lookup_account"]


async def test_each_case_runs_several_times():
    outcomes = iter([FRAUD_RUN, FRAUD_RUN[1:], FRAUD_RUN])
    seen = []

    async def run_case(message):
        seen.append(message)
        return next(outcomes)

    [summary] = await evaluate_trajectories([FRAUD], run_case, runs=3)
    assert seen == ["msg", "msg", "msg"]
    assert summary == CaseSummary("t01", 3, 2, {"did not delegate to fraud-investigator": 1})
    with pytest.raises(ValueError):
        await evaluate_trajectories([FRAUD], run_case, runs=0)


def test_report_format():
    report = format_trajectory_report(
        [CaseSummary("t01", 3, 3), CaseSummary("t02", 3, 1, {"did not escalate": 2, "run failed": 1})]
    )
    assert report == (
        "t01: 3/3\n"
        "t02: 1/3  did not escalate (2), run failed (1)\n"
        "Cases passing every run: 1 of 2  Runs passing: 4 of 6"
    )


def test_the_labelled_cases_load():
    cases = load_trajectory_cases()
    assert len(cases) >= 6
    assert cases[0].expect_delegation == "fraud-investigator"
    assert all(isinstance(case.expect_escalation, bool) for case in cases)
