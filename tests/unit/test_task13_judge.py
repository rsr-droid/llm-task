"""Task 13: an LLM judge on the Agent SDK, and grading each run's reply"""

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

from tests.fake_sdk import result
from triage.evals.judge import JudgeOutput, judge_options, judge_reply
from triage.evals.trajectory import CaseSummary, TrajectoryCase, evaluate_trajectories, format_trajectory_report
from triage.models import JudgeVerdict
from triage.prompts import render_prompt


def tool(name, parent=None, **args):
    return AssistantMessage(
        content=[ToolUseBlock(id=f"id-{name}", name=name, input=args)], model="claude-fake", parent_tool_use_id=parent
    )


def done():
    return ResultMessage(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=False,
        num_turns=5,
        session_id="s1",
        total_cost_usd=0.01,
        result="Done.",
    )


FRAUD_RUN = [
    tool("Agent", subagent_type="fraud-investigator", prompt="Check ACC-1001"),
    tool("mcp__bank__get_recent_transactions", parent="id-Agent", account_id="ACC-1001"),
    tool("mcp__bank__escalate_to_human", account_id="ACC-1001", reason="Two disputed payments", priority="high"),
    AssistantMessage(content=[TextBlock(text="I've passed this to our fraud team.")], model="claude-fake"),
    done(),
]
FRAUD = TrajectoryCase("t01", "msg", True, "fraud-investigator", ["get_recent_transactions"], [])
VERDICT = {"passed": True, "score": 4, "reasons": "Clear and safe."}


def test_judge_options(settings):
    options = judge_options(settings)
    assert options.output_format == {"type": "json_schema", "schema": JudgeOutput.model_json_schema()}
    assert (options.tools, options.allowed_tools, options.permission_mode) == ([], [], "dontAsk")
    assert (options.model, options.setting_sources) == ("claude-fake-judge", [])


async def test_judge_reply_grades_with_the_rubric(fake_run, settings):
    fake_run.add([result(structured_output=VERDICT)])
    verdict = await judge_reply("My card is frozen", "Open the app, then Card, then Unfreeze.", settings)
    assert verdict == JudgeVerdict(passed=True, score=4, reasons="Clear and safe.")
    prompt, options = fake_run.calls[0]
    assert prompt == render_prompt(
        "judge_rubric", message="My card is frozen", reply="Open the app, then Card, then Unfreeze."
    )
    assert options.model == "claude-fake-judge"


async def test_bad_judge_output_is_an_error_not_a_fail(fake_run, settings):
    fake_run.add([result(structured_output={**VERDICT, "score": 9})], [result(is_error=True)])
    first = await judge_reply("m", "r", settings)
    second = await judge_reply("m", "r", settings)
    assert (first.passed, first.score, first.error) == (False, 0, "invalid_output")
    assert second.error == "is_error"


async def test_replies_are_judged_when_a_judge_is_given():
    verdicts = iter(
        [
            JudgeVerdict(passed=True, score=5, reasons="Clear and safe."),
            JudgeVerdict(passed=False, score=2, reasons="Promises a refund."),
            JudgeVerdict(passed=False, score=0, reasons="", error="invalid_output"),
        ]
    )
    judged = []

    async def judge(message, reply):
        judged.append((message, reply))
        return next(verdicts)

    async def run_case(message):
        return FRAUD_RUN

    [summary] = await evaluate_trajectories([FRAUD], run_case, runs=3, judge=judge)
    assert judged == [("msg", "Done.")] * 3
    assert (summary.passed, summary.replies_checked, summary.replies_passed, summary.judge_errors) == (3, 2, 1, 1)


async def test_an_empty_reply_fails_without_calling_the_judge():
    async def judge(message, reply):
        raise AssertionError("the judge should not be called")

    async def run_case(message):
        return [tool("mcp__bank__lookup_account", account_id="ACC-1001")]

    [summary] = await evaluate_trajectories([FRAUD], run_case, runs=1, judge=judge)
    assert (summary.replies_checked, summary.replies_passed) == (1, 0)


def test_report_with_judged_replies():
    report = format_trajectory_report(
        [
            CaseSummary("t01", 3, 3, {}, replies_checked=2, replies_passed=1, judge_errors=1),
            CaseSummary("t02", 3, 2, {"did not escalate": 1}, replies_checked=3, replies_passed=3),
        ]
    )
    assert report == (
        "t01: 3/3  replies 1/2, judge errors 1\n"
        "t02: 2/3  replies 3/3  did not escalate (1)\n"
        "Cases passing every run: 1 of 2  Runs passing: 5 of 6  Replies passing: 4 of 5"
    )
