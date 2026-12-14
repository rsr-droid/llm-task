"""Task 18: a policy agent with a search tool, and citations checked in code"""

import logging

import pytest

from tests.fake_sdk import result, text
from triage.policy_agent import NOT_FOUND, answer_policy_question, build_policy_tool, policy_options
from triage.prompts import render_prompt
from triage.search import Chunk, Hit
from triage.tools import ToolError

HITS = [
    Hit(Chunk("card-freezing#1", "card-freezing", "We freeze a card when a payment looks unusual."), 0.8),
    Hit(Chunk("card-freezing#2", "card-freezing", "Unfreeze it in the app under Card, then Unfreeze."), 0.6),
]


class StubIndex:
    def __init__(self):
        self.searches = []

    def search(self, query, k=3, min_score=0.0):
        self.searches.append((query, k))
        return HITS[:k]


def test_the_tool_returns_extracts_and_records_their_ids():
    index, retrieved = StubIndex(), []
    tool = build_policy_tool(index, retrieved)
    first = tool.func(query="unfreeze my card")
    tool.func(query="frozen card", k=1)
    assert [r["id"] for r in first["results"]] == ["card-freezing#1", "card-freezing#2"]
    assert first["results"][1] == {
        "id": "card-freezing#2",
        "policy": "card-freezing",
        "text": "Unfreeze it in the app under Card, then Unfreeze.",
        "score": 0.6,
    }
    assert retrieved == ["card-freezing#1", "card-freezing#2"]
    assert index.searches == [("unfreeze my card", 3), ("frozen card", 1)]
    assert tool.input_schema["required"] == ["query"]


def test_bad_tool_input_is_a_tool_error():
    tool = build_policy_tool(StubIndex(), [])
    with pytest.raises(ToolError, match="query must not be empty"):
        tool.func(query="  ")
    with pytest.raises(ToolError, match="k must be between 1 and 5"):
        tool.func(query="fees", k=9)


def test_policy_options(settings):
    options = policy_options(StubIndex(), settings, [])
    assert options.allowed_tools == ["mcp__bank__search_policies"]
    assert (options.tools, options.permission_mode, options.setting_sources) == ([], "dontAsk", [])
    assert options.system_prompt == render_prompt("policy_qa_system")


def searched_then_answered(retrieved, answer):
    def reply(prompt, options):
        retrieved.extend(["card-freezing#1", "card-freezing#2"])  # what the tool would have recorded
        return [text(answer), result(answer)]

    return reply


async def test_only_citations_to_retrieved_chunks_are_kept(fake_run, settings):
    retrieved = []
    answer = "Use the app [card-freezing#2]. Fees apply [overdraft-fees#1]. Again [card-freezing#2]."
    fake_run.add(searched_then_answered(retrieved, answer))
    result_ = await answer_policy_question("How do I unfreeze?", StubIndex(), settings, retrieved)
    assert (result_.text, result_.citations) == (answer, ["card-freezing#2"])
    assert result_.retrieved == ["card-freezing#1", "card-freezing#2"]
    assert fake_run.calls[0][0] == "How do I unfreeze?"


async def test_uncited_answers_become_not_found(fake_run, settings, caplog):
    retrieved = []
    fake_run.add(searched_then_answered(retrieved, "You can unfreeze it at any branch."))
    with caplog.at_level(logging.WARNING):
        answer = await answer_policy_question("How do I unfreeze?", StubIndex(), settings, retrieved)
    assert (answer.text, answer.citations) == (NOT_FOUND, [])
    assert "Uncited answer replaced with not-found" in caplog.text


async def test_not_found_is_passed_through(fake_run, settings):
    fake_run.add([text(NOT_FOUND), result(NOT_FOUND)])
    answer = await answer_policy_question("What's the weather?", StubIndex(), settings)
    assert (answer.text, answer.citations, answer.retrieved) == (NOT_FOUND, [], [])
