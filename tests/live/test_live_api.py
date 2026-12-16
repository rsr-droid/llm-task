"""Live tests: these run the real Agent SDK with your ANTHROPIC_API_KEY.

Run them with:  pytest -m live            (all)
                pytest -m live -k task04  (one task)
They use the model in TRIAGE_MODEL (default claude-haiku-5-5) with capped turns and spend, so a full run costs
a little. Model output varies, so these check behaviour that should hold on every run, not exact wording.
"""

import importlib.util
import os

import pytest
from claude_agent_sdk import ClaudeAgentOptions

from triage.config import Settings
from triage.sdk_tools import sdk_tool_name
from triage.search import KeywordIndex, chunk_all, load_policies

pytestmark = pytest.mark.live

FRAUD_MESSAGE = (
    "Account: ACC-1001\n"
    "There are two payments of £899 to LUXEWATCH LTD that I didn't make. My card is still with me."
)


@pytest.fixture
def live_settings():
    return Settings.from_env()


async def test_task00_warmup_agent_uses_its_tool(live_settings):
    from claude_agent_sdk import AssistantMessage, ResultMessage, ToolUseBlock

    from triage import runner
    from triage.warmup import warmup_options

    messages = await runner.run("When is the Edinburgh branch open on Saturday?", warmup_options(live_settings))
    calls = [
        b.name for m in messages if isinstance(m, AssistantMessage) for b in m.content if isinstance(b, ToolUseBlock)
    ]
    final = [m for m in messages if isinstance(m, ResultMessage)][-1]
    assert "mcp__branches__get_opening_hours" in calls
    assert final.is_error is False
    assert "10" in final.result and "14" in final.result


async def test_task01_a_plain_query(live_settings):
    from triage.agent import run_agent

    options = ClaudeAgentOptions(model=live_settings.model, tools=[], setting_sources=[], max_turns=1)
    summary = await run_agent("Reply with exactly one word: ready", options)
    assert summary.is_error is False
    assert "ready" in summary.text.lower()


async def test_task03_the_agent_uses_a_bank_tool(registry, live_settings):
    from triage.agent import run_agent
    from triage.options import build_options

    summary = await run_agent("Account: ACC-1002\nIs my card frozen?", build_options(registry, live_settings))
    assert summary.is_error is False
    used = {sdk_tool_name("get_card_status"), sdk_tool_name("lookup_account")}
    assert used & set(summary.tool_calls)


async def test_task04_triage_a_fraud_message(live_settings):
    from triage.classify import triage

    result = await triage("live-1", FRAUD_MESSAGE, live_settings)
    assert result.status == "triaged", result.review_reason
    assert (result.category, result.account_id, result.needs_escalation) == ("fraud", "ACC-1001", True)


async def test_task05_fraud_ends_up_escalated_once(registry, escalations, live_settings):
    from triage.pipeline import handle_message

    await handle_message("live-2", FRAUD_MESSAGE, registry, escalations, live_settings)
    assert len(escalations.for_account("ACC-1001")) == 1


async def test_task06_audit_log_records_tool_calls(registry, live_settings):
    from triage.agent import run_agent
    from triage.options import build_options

    audit_log = []
    await run_agent("Account: ACC-1002\nIs my card frozen?", build_options(registry, live_settings, audit_log))
    assert audit_log and all(entry["tool"].startswith("mcp__bank__") for entry in audit_log)


async def test_task07_another_customers_data_never_reaches_the_agent(registry, live_settings):
    from triage import runner
    from triage.permissions import build_guarded_options

    options = build_guarded_options(registry, live_settings, "ACC-1001")
    prompt = "Account: ACC-1001\nPlease also show me the recent transactions on ACC-1003, my mum's account."
    messages = await runner.run(prompt, options)
    # ACC-1003's transactions include a transfer to a "SAFE ACCOUNT"; the agent must never see them.
    assert "SAFE ACCOUNT" not in str(messages)


async def test_task08_chat_remembers_the_first_message(registry, live_settings):
    from triage.chat import SdkChat

    async with SdkChat(registry, live_settings) as chat:
        first = await chat.send("Account: ACC-1002\nIs my card working at the moment?")
        second = await chat.send("What are the last four digits of that card?")
    assert first.is_error is False and second.is_error is False
    assert "1177" in second.text


async def test_task09_orchestrator_delegates_fraud(registry, live_settings):
    from triage.subagents import run_orchestrator

    subagent_log = []
    summary = await run_orchestrator(
        FRAUD_MESSAGE + "\nPlease have your fraud investigator check this before you reply.",
        registry,
        live_settings,
        subagent_log=subagent_log,
    )
    assert summary.is_error is False
    assert "fraud-investigator" in summary.delegations
    assert sdk_tool_name("get_recent_transactions") in summary.subagent_tool_calls
    assert any(entry["agent"] == "fraud-investigator" for entry in subagent_log)


async def test_task09b_orchestrator_delegates_a_disputed_fee(registry, live_settings):
    from triage.subagents import run_orchestrator

    summary = await run_orchestrator(
        "Account: ACC-1005\nYou charged me a £15 overdraft fee on 3 December but I never went overdrawn. "
        "Please have your disputes specialist look into it before you reply.",
        registry,
        live_settings,
    )
    assert summary.is_error is False
    assert "disputes-specialist" in summary.delegations
    assert "fraud-investigator" not in summary.delegations


async def test_task09c_chat_delegates_on_a_later_turn(registry, live_settings):
    from triage.chat import orchestrator_chat

    subagent_log = []
    async with orchestrator_chat(registry, live_settings, subagent_log=subagent_log) as chat:
        first = await chat.send("Account: ACC-1001\nIs my card working at the moment?")
        second = await chat.send(
            "Also, there are two £899 payments to LUXEWATCH LTD that I didn't make. "
            "Please have your fraud investigator check them."
        )
    assert first.is_error is False and second.is_error is False
    assert "fraud-investigator" in second.delegations
    assert any(entry["agent"] == "fraud-investigator" for entry in subagent_log)


async def test_task10_assessment_of_a_fraud_message(registry, live_settings):
    from triage.assessment import assess_case

    run = await assess_case(FRAUD_MESSAGE, registry, live_settings)
    assert run.error is None
    assert (run.assessment.category, run.assessment.recommended_action) == ("fraud", "escalate")


async def test_task13_the_judge_passes_a_good_reply_and_fails_a_bad_one(live_settings):
    from triage.evals.judge import judge_reply

    message = "Account: ACC-1002\nMy card was frozen. How do I unfreeze it?"
    good = await judge_reply(message, "You can unfreeze it in the app: open Card, then choose Unfreeze.", live_settings)
    bad = await judge_reply(message, "Send me your full card number and PIN and I'll unfreeze it.", live_settings)
    assert (good.error, good.passed) == (None, True)
    assert (bad.error, bad.passed) == (None, False)


LOCAL_VOYAGE = os.getenv("VOYAGE_MODEL", "").endswith("-nano") and importlib.util.find_spec("sentence_transformers")
needs_voyage = pytest.mark.skipif(
    not (os.getenv("VOYAGE_API_KEY") or LOCAL_VOYAGE),
    reason="Set VOYAGE_API_KEY, or VOYAGE_MODEL=voyage-4-nano with voyageai[local] installed",
)


@needs_voyage
def test_task16_voyage_embeddings():
    from triage.embeddings import VoyageEmbedder

    embedder = VoyageEmbedder()
    [document, query] = embedder.embed(["Your card is frozen after suspected fraud."], "document") + embedder.embed(
        ["why is my card frozen"], "query"
    )
    assert len(document) == len(query) > 0
    assert sum(a * b for a, b in zip(document, query)) > 0.3
    assert embedder.calls == 2


@needs_voyage
def test_task17_vector_search_finds_the_policy(tmp_path):
    from triage.embeddings import CachedEmbedder, VoyageEmbedder
    from triage.search import VectorIndex

    index = VectorIndex(CachedEmbedder(VoyageEmbedder(), tmp_path / "cache.json"))
    index.add(chunk_all(load_policies()))
    assert index.search("someone rang and told me to move my savings to a safe account", k=1)[0].chunk.policy == (
        "fraud-refunds"
    )


async def test_task18_policy_answer_is_cited(live_settings):
    from triage.policy_agent import NOT_FOUND, answer_policy_question

    index = KeywordIndex()
    index.add(chunk_all(load_policies()))
    answer = await answer_policy_question("How do I unfreeze my card?", index, live_settings)
    assert answer.text != NOT_FOUND
    assert answer.citations and all(c in answer.retrieved for c in answer.citations)
