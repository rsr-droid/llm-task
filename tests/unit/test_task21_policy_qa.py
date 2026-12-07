"""Task 21: answering from policies with citations, and the search_policies tool"""

import json
import logging

from tests.fake_anthropic import text_response, tool_use_response
from triage.agent import run_agent
from triage.policy_qa import NOT_FOUND, add_policy_tool, answer_policy_question
from triage.search import Chunk, Hit, KeywordIndex, chunk_all, load_policies


class StubIndex:
    def __init__(self, hits):
        self.hits = hits
        self.queries = []

    def search(self, query, k=3, min_score=0.0):
        self.queries.append((query, k, min_score))
        return self.hits[:k]


HITS = [
    Hit(Chunk("card-freezing#1", "card-freezing", "We freeze a card automatically..."), 0.8),
    Hit(Chunk("card-freezing#2", "card-freezing", "Unfreeze it in the app under Card, then Unfreeze."), 0.7),
]


def test_no_hits_means_not_found_without_calling_the_api(fake, llm):
    answer = answer_policy_question(llm, StubIndex([]), "What's the weather?")
    assert (answer.text, answer.citations) == (NOT_FOUND, [])
    assert fake.requests == []


def test_prompt_contains_the_extracts_with_ids(fake, llm):
    fake.queue(text_response("Use the app [card-freezing#2]."))
    answer_policy_question(llm, StubIndex(HITS), "How do I unfreeze my card?")
    user = fake.requests[0]["messages"][0]["content"]
    assert "[card-freezing#1]\nWe freeze a card automatically..." in user
    assert user.rstrip().endswith("Question: How do I unfreeze my card?")
    assert "square brackets" in fake.requests[0]["system"]


def test_keeps_only_citations_to_retrieved_extracts(fake, llm):
    fake.queue(text_response("Use the app [card-freezing#2]. Fees apply [overdraft-fees#1]. [card-freezing#2]"))
    answer = answer_policy_question(llm, StubIndex(HITS), "How do I unfreeze my card?")
    assert answer.citations == ["card-freezing#2"]
    assert answer.text.startswith("Use the app")


def test_uncited_answer_is_replaced(fake, llm, caplog):
    fake.queue(text_response("Just call us."))
    with caplog.at_level(logging.WARNING):
        answer = answer_policy_question(llm, StubIndex(HITS), "How do I unfreeze my card?")
    assert answer.text == NOT_FOUND
    assert "Uncited answer replaced with not-found" in caplog.messages


def test_model_not_found_passes_through(fake, llm):
    fake.queue(text_response(NOT_FOUND))
    assert answer_policy_question(llm, StubIndex(HITS), "Do you sell mortgages?").text == NOT_FOUND


def test_passes_k_and_min_score_to_the_index(fake, llm):
    index = StubIndex([])
    answer_policy_question(llm, index, "q", k=2, min_score=0.5)
    assert index.queries == [("q", 2, 0.5)]


def test_policy_tool_is_registered_and_searches(registry):
    index = KeywordIndex()
    index.add(chunk_all(load_policies()))
    add_policy_tool(registry, index)
    result = registry.get("search_policies").func(query="replacement card arrive", k=2)
    assert len(result["results"]) == 2
    assert result["results"][0]["policy"] == "replacement-cards"
    assert set(result["results"][0]) == {"id", "policy", "text", "score"}


def test_agent_can_use_the_policy_tool(fake, llm, registry):
    index = KeywordIndex()
    index.add(chunk_all(load_policies()))
    add_policy_tool(registry, index)
    fake.queue(tool_use_response(("search_policies", {"query": "unfreeze card"})), text_response("Done."))
    run_agent(llm, registry, "How do I unfreeze my card?")
    content = json.loads(fake.requests[1]["messages"][2]["content"][0]["content"])
    assert content["results"][0]["policy"] == "card-freezing"
