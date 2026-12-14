"""Task 15: compare two system prompts on the trajectory eval"""

import pytest

from tests.fake_sdk import result, text, tool_call
from triage.evals.compare import compare_prompts, format_comparison, is_regression, make_run_case, pass_rate
from triage.evals.trajectory import CaseSummary, TrajectoryCase
from triage.prompts import render_prompt

FRAUD = TrajectoryCase("t01", "Account: ACC-1001\nTwo payments", True, "fraud-investigator", [], [])
GOOD_RUN = [
    tool_call("Agent", subagent_type="fraud-investigator"),
    tool_call("mcp__bank__escalate_to_human", account_id="ACC-1001", reason="Disputed payments", priority="high"),
    text("Passed to our fraud team."),
    result("Passed to our fraud team."),
]
LAZY_RUN = [text("Please call us."), result("Please call us.")]


def by_prompt(prompt, options):
    return GOOD_RUN if options.system_prompt == render_prompt("orchestrator_system") else LAZY_RUN


async def test_run_case_uses_the_named_prompt(fake_run, settings):
    fake_run.add(by_prompt)
    messages = await make_run_case(settings, "orchestrator_system_v2")("Hello")
    assert messages == LAZY_RUN
    prompt, options = fake_run.calls[0]
    assert (prompt, options.system_prompt) == ("Hello", render_prompt("orchestrator_system_v2"))
    assert "fraud-investigator" in options.agents


def test_pass_rate_counts_runs_across_cases():
    assert pass_rate([CaseSummary("a", 3, 3), CaseSummary("b", 3, 0)]) == 0.5
    with pytest.raises(ValueError):
        pass_rate([])


async def test_compare_runs_both_prompts_on_the_same_cases(fake_run, settings):
    fake_run.add(*[by_prompt] * 4)
    assert await compare_prompts([FRAUD], "orchestrator_system", "orchestrator_system_v2", settings, runs=2) == (
        1.0,
        0.0,
    )
    prompts = [options.system_prompt for _, options in fake_run.calls]
    assert prompts == [render_prompt("orchestrator_system")] * 2 + [render_prompt("orchestrator_system_v2")] * 2


def test_regression_and_format():
    assert is_regression(0.9, 0.75, 0.1) and not is_regression(0.9, 0.85, 0.1)
    assert format_comparison("v1", 0.9, "v2", 0.5, 0.1) == (
        "v1: 90.0% of runs passing\nv2: 50.0% of runs passing\nREGRESSION: v2 is 40.0 points below v1"
    )
    assert format_comparison("v1", 0.9, "v2", 0.85, 0.1).endswith("\nNo regression")
