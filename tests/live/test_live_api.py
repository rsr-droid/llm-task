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
from triage.evals.grounding import check_grounding
from triage.evals.judge import judge_reply
from triage.llm import LLMClient
from triage.policy_qa import NOT_FOUND, PolicyAnswer, answer_policy_question
from triage.reply import draft_reply
from triage.sdk_agent import run_sdk_agent, sdk_tool_name
from triage.search import Chunk, Hit, KeywordIndex, chunk_all, load_policies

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


@needs_voyage
def test_task23_hybrid_search_finds_the_policy(tmp_path, keyword_index):
    from triage.embeddings import CachedEmbedder, VoyageEmbedder
    from triage.hybrid import HybridIndex
    from triage.search import VectorIndex

    vector = VectorIndex(CachedEmbedder(VoyageEmbedder(), tmp_path / "cache.json"))
    vector.add(chunk_all(load_policies()))
    hits = HybridIndex(keyword_index, vector).search("I can't sign in on my new mobile", k=3)
    assert any(hit.chunk.policy == "app-access" for hit in hits)


UNFREEZE = Hit(
    Chunk(
        "card-freezing#2", "card-freezing", "A customer can unfreeze their card in the app under Card, then Unfreeze."
    ),
    0.7,
)


def test_task24_judge_accepts_a_supported_answer(live_llm):
    answer = PolicyAnswer(
        "Unfreeze it in the app under Card, then Unfreeze [card-freezing#2].", ["card-freezing#2"], [UNFREEZE]
    )
    verdict = check_grounding(live_llm, "How do I unfreeze my card?", answer)
    assert (verdict.error, verdict.supported) == (None, True)


def test_task24_judge_catches_a_claim_the_extract_doesnt_support(live_llm):
    answer = PolicyAnswer(
        "Visit any branch with photo ID and we'll unfreeze it within 2 hours [card-freezing#2].",
        ["card-freezing#2"],
        [UNFREEZE],
    )
    verdict = check_grounding(live_llm, "How do I unfreeze my card?", answer)
    assert (verdict.error, verdict.supported) == (None, False)
    assert verdict.unsupported
