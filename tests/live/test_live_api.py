"""Live tests: these call the real Anthropic API with your ANTHROPIC_API_KEY.

Run them with:  pytest -m live            (all)
                pytest -m live -k task01  (one task)
They use the model in TRIAGE_MODEL (default claude-haiku-5-5) and small token limits, so a full run costs
a few pence. Model output varies, so these check behaviour that should hold on every run, not exact wording.
"""

import importlib.util
import os

import pytest

from triage.agent import run_agent
from triage.classify import triage
from triage.evals.judge import judge_reply
from triage.llm import LLMClient
from triage.policy_qa import NOT_FOUND, answer_policy_question
from triage.reply import draft_reply
from triage.sdk_agent import run_sdk_agent, sdk_tool_name
from triage.search import KeywordIndex, chunk_all, load_policies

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


async def test_task10_and_11_sdk_agent(registry):
    audit_log = []
    run = await run_sdk_agent(
        "Account: ACC-1002\nIs my card frozen? Check and tell me.", registry, LLMClient().settings, audit_log
    )
    assert run.is_error is False
    assert sdk_tool_name("get_card_status") in run.tool_calls
    assert run.num_turns <= 8
    assert any(entry["tool"] == sdk_tool_name("get_card_status") for entry in audit_log)


# ---- Level 3 ----

LOCAL_VOYAGE = os.getenv("VOYAGE_MODEL", "").endswith("-nano") and importlib.util.find_spec("sentence_transformers")
needs_voyage = pytest.mark.skipif(
    not (os.getenv("VOYAGE_API_KEY") or LOCAL_VOYAGE),
    reason="Set VOYAGE_API_KEY, or VOYAGE_MODEL=voyage-4-nano with voyageai[local] installed",
)


@needs_voyage
def test_task19_voyage_embeddings():
    from triage.embeddings import VoyageEmbedder

    embedder = VoyageEmbedder()
    [document, query] = embedder.embed(["Your card is frozen after suspected fraud."], "document") + embedder.embed(
        ["why is my card frozen"], "query"
    )
    assert len(document) == len(query) > 0
    assert sum(a * b for a, b in zip(document, query)) > 0.3
    assert embedder.calls == 2


@needs_voyage
def test_task20_vector_search_finds_the_policy(tmp_path):
    from triage.embeddings import CachedEmbedder, VoyageEmbedder
    from triage.search import VectorIndex

    index = VectorIndex(CachedEmbedder(VoyageEmbedder(), tmp_path / "cache.json"))
    index.add(chunk_all(load_policies()))
    assert index.search("someone rang and told me to move my savings to a safe account", k=1)[0].chunk.policy == (
        "fraud-refunds"
    )


@pytest.fixture
def keyword_index():
    index = KeywordIndex()
    index.add(chunk_all(load_policies()))
    return index


def test_task21_policy_answer_is_cited(live_llm, keyword_index):
    answer = answer_policy_question(
        live_llm, keyword_index, "How long does a replacement card take to arrive?", min_score=0.1
    )
    assert answer.text != NOT_FOUND
    assert any(citation.startswith("replacement-cards#") for citation in answer.citations)


def test_task21_policy_question_outside_the_policies(live_llm, keyword_index):
    answer = answer_policy_question(
        live_llm, keyword_index, "What interest rate do your mortgages have?", min_score=0.0
    )
    assert answer.text == NOT_FOUND or answer.citations


# ---- Subagents (Tasks 23 and 24) ----

FRAUD_MESSAGE = (
    "Account: ACC-1001\n" "There are two payments of £899 to LUXEWATCH LTD that I didn't make. Please look into it."
)


def test_task23_orchestrator_delegates_to_the_fraud_investigator(live_llm, registry, escalations):
    from triage.subagents import run_orchestrator

    result = run_orchestrator(live_llm, registry, FRAUD_MESSAGE)
    assert result.stop_reason == "end_turn"
    assert "fraud-investigator" in [run.agent for run in result.subagent_runs]
    investigator = next(run for run in result.subagent_runs if run.agent == "fraud-investigator")
    assert "ACC-1001" in investigator.task
    assert any(call.name == "get_recent_transactions" for call in investigator.result.tool_calls)
    assert escalations.for_account("ACC-1001")


async def test_task24_sdk_orchestrator_uses_a_subagent(registry):
    from triage.sdk_subagents import run_sdk_orchestrator

    subagent_log = []
    run = await run_sdk_orchestrator(
        FRAUD_MESSAGE + "\nUse the fraud-investigator agent and wait for its report before you answer.",
        registry,
        LLMClient().settings,
        subagent_log=subagent_log,
    )
    assert run.is_error is False
    assert "fraud-investigator" in run.delegations
    assert sdk_tool_name("get_recent_transactions") in run.subagent_tool_calls
    assert any(entry["agent"] == "fraud-investigator" for entry in subagent_log)
