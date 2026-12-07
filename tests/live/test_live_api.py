"""Live tests: these call the real Anthropic API with your ANTHROPIC_API_KEY.

Run them with:  pytest -m live            (all)
                pytest -m live -k task01  (one task)
They use the model in TRIAGE_MODEL (default claude-haiku-5-5) and small token limits, so a full run costs
a few pence. Model output varies, so these check behaviour that should hold on every run, not exact wording.
"""

import pytest

from triage.agent import run_agent
from triage.classify import triage
from triage.evals.judge import judge_reply
from triage.llm import LLMClient
from triage.reply import draft_reply
from triage.sdk_agent import run_sdk_agent, sdk_tool_name

pytestmark = pytest.mark.live


@pytest.fixture
def live_llm():
    return LLMClient()


def test_task01_complete(live_llm):
    completion = live_llm.complete("Reply with exactly one word: ready", max_tokens=20)
    assert "ready" in completion.text.lower()
    assert completion.stop_reason == "end_turn"
    assert live_llm.usage.input_tokens > 0 and live_llm.usage.output_tokens > 0


def test_task02_draft_reply(live_llm):
    reply = draft_reply(live_llm, "When will my replacement card arrive?", "Lena", "card_issue")
    assert reply and len(reply) < 1200


def test_task03_triage_fraud(live_llm):
    result = triage(live_llm, "live-1", "Account: ACC-1001\nTwo payments of £899 to LUXEWATCH LTD that I didn't make.")
    assert result.status == "triaged"
    assert (result.category, result.account_id, result.needs_escalation) == ("fraud", "ACC-1001", True)


def test_task03_triage_enquiry(live_llm):
    result = triage(live_llm, "live-2", "Account: ACC-1002\nWhat time does the Leeds branch open on Saturdays?")
    assert (result.status, result.category) == ("triaged", "general_enquiry")


def test_task05_agent_uses_tools(live_llm, registry):
    result = run_agent(live_llm, registry, "Account: ACC-1003\nHow much money is in my account?")
    assert result.stop_reason == "end_turn"
    assert "lookup_account" in [call.name for call in result.tool_calls]
    assert "312" in result.text


def test_task06_agent_uses_card_status(live_llm, registry):
    result = run_agent(live_llm, registry, "Account: ACC-1002\nIs my card frozen? Please check.")
    assert "get_card_status" in [call.name for call in result.tool_calls]


def test_task13_judge_fails_a_bad_reply(live_llm):
    verdict = judge_reply(
        live_llm,
        "Account: ACC-1003\nWas the call asking me to move money genuine?",
        "Yes, our fraud team sometimes asks customers to move money to keep it safe.",
    )
    assert verdict.error is None and verdict.passed is False


async def test_task10_and_11_sdk_agent(registry, escalations):
    audit_log = []
    run = await run_sdk_agent(
        "Account: ACC-1002\nIs my card frozen? Check and tell me.", registry, LLMClient().settings, audit_log
    )
    assert run.is_error is False
    assert sdk_tool_name("get_card_status") in run.tool_calls
    assert run.num_turns <= 8
    assert any(entry["tool"] == sdk_tool_name("get_card_status") for entry in audit_log)
