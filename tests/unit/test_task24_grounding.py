"""Task 24: checking that answers are supported by the extracts they cite"""

import re
from unittest.mock import patch

import pytest

from tests.fake_anthropic import json_response, text_response
from triage.evals.grounding import (
    GroundingResult,
    GroundingVerdict,
    build_grounding_report,
    check_grounding,
    evaluate_grounding,
    format_grounding_report,
    main,
)
from triage.evals.retrieval import RetrievalCase
from triage.policy_qa import NOT_FOUND, PolicyAnswer
from triage.prompts import render_prompt
from triage.search import Chunk, Hit

HITS = [
    Hit(Chunk("card-freezing#1", "card-freezing", "We freeze a card automatically when a payment looks unusual."), 0.8),
    Hit(Chunk("card-freezing#2", "card-freezing", "Unfreeze it in the app under Card, then Unfreeze."), 0.7),
]
ANSWER = PolicyAnswer("You can unfreeze it at any branch [card-freezing#2].", ["card-freezing#2"], HITS)


def claims(*pairs):
    return json_response({"claims": [{"claim": claim, "supported": ok} for claim, ok in pairs]})


def test_sends_only_the_cited_extracts_to_the_judge(fake, llm):
    fake.queue(claims(("You can unfreeze it at any branch", False)))
    check_grounding(llm, "How do I unfreeze my card?", ANSWER)
    request = fake.requests[0]
    assert request["model"] == "claude-fake-judge"
    assert request["output_config"]["format"]["type"] == "json_schema"
    assert request["messages"][0]["content"] == render_prompt(
        "grounding_judge",
        question="How do I unfreeze my card?",
        extracts="[card-freezing#2]\nUnfreeze it in the app under Card, then Unfreeze.",
        answer=ANSWER.text,
    )
    assert "card-freezing#1" not in request["messages"][0]["content"]


def test_cited_extracts_follow_the_citation_order(fake, llm):
    fake.queue(claims(("a", True)))
    answer = PolicyAnswer("A [card-freezing#2]. B [card-freezing#1].", ["card-freezing#2", "card-freezing#1"], HITS)
    check_grounding(llm, "Q", answer)
    content = fake.requests[0]["messages"][0]["content"]
    assert content.index("[card-freezing#2]\nUnfreeze") < content.index("[card-freezing#1]\nWe freeze")


def test_every_claim_supported(fake, llm):
    fake.queue(claims(("Unfreeze in the app", True), ("Go to Card, then Unfreeze", True)))
    assert check_grounding(llm, "Q", ANSWER) == GroundingVerdict(True, [])
    assert llm.usage.calls == 1


def test_unsupported_claims_are_listed(fake, llm):
    fake.queue(claims(("Unfreeze in the app", True), ("You can unfreeze at a branch", False)))
    assert check_grounding(llm, "Q", ANSWER) == GroundingVerdict(False, ["You can unfreeze at a branch"])


def test_no_claims_is_an_error(fake, llm):
    fake.queue(claims())
    assert check_grounding(llm, "Q", ANSWER) == GroundingVerdict(False, [], "no_claims")


def test_bad_judge_output_is_an_error_not_a_crash(fake, llm):
    fake.queue(
        json_response("SUPPORTED"),
        text_response('{"claims": [{"cla', stop_reason="max_tokens"),
        json_response({"claims": [{"claim": "a", "supported": True}]}, stop_reason="max_tokens"),
    )
    assert check_grounding(llm, "Q", ANSWER) == GroundingVerdict(False, [], "invalid_output")
    truncated = check_grounding(llm, "Q", ANSWER)
    assert (truncated.supported, truncated.error is not None) == (False, True)
    assert check_grounding(llm, "Q", ANSWER) == GroundingVerdict(False, [], "stop_reason=max_tokens")


def test_not_found_answers_are_not_judged(fake, llm):
    with pytest.raises(ValueError):
        check_grounding(llm, "Q", PolicyAnswer(NOT_FOUND))
    assert fake.requests == []


CASES = [RetrievalCase(f"r{i}", f"question {i}", "card-freezing") for i in range(1, 5)]


def test_evaluate_grounding_checks_only_real_answers(llm):
    answers = {
        "question 1": PolicyAnswer(NOT_FOUND),
        "question 2": ANSWER,
        "question 3": ANSWER,
        "question 4": ANSWER,
    }
    verdicts = [
        GroundingVerdict(True),
        GroundingVerdict(False, ["at a branch"]),
        GroundingVerdict(False, [], "no_claims"),
    ]

    def fake_answer(llm, index, question, k, min_score):
        return answers[question]

    with (
        patch("triage.evals.grounding.answer_policy_question", side_effect=fake_answer) as answer,
        patch("triage.evals.grounding.check_grounding", side_effect=verdicts) as check,
    ):
        results = evaluate_grounding(llm, "index", CASES, k=2, min_score=0.1)
    assert answer.call_args_list[0].args == (llm, "index", "question 1")
    assert answer.call_args_list[0].kwargs == {"k": 2, "min_score": 0.1}
    assert check.call_count == 3
    assert results == [
        GroundingResult("r1", "not_found"),
        GroundingResult("r2", "supported"),
        GroundingResult("r3", "unsupported", ["at a branch"]),
        GroundingResult("r4", "error"),
    ]


def test_report_and_format():
    results = [
        GroundingResult("r1", "not_found"),
        GroundingResult("r2", "supported"),
        GroundingResult("r3", "unsupported", ["at a branch"]),
        GroundingResult("r4", "error"),
    ]
    report = build_grounding_report(results)
    assert report == {
        "cases": 4,
        "answered": 3,
        "not_found": 1,
        "judged": 2,
        "supported": 1,
        "errors": 1,
        "support_rate": 0.5,
        "unsupported_ids": ["r3"],
    }
    assert format_grounding_report(report) == (
        "Answered: 3 of 4  Not found: 1\nSupported: 1 of 2 (50.0%)  Judge errors: 1\nUnsupported: r3"
    )


def test_report_edge_cases():
    with pytest.raises(ValueError):
        build_grounding_report([])
    report = build_grounding_report([GroundingResult("r1", "not_found")])
    assert report["support_rate"] == 0.0
    assert format_grounding_report(report).endswith("Unsupported: none")


def cite_first_extract(body):
    """Answers with a citation to the first extract in the prompt, whatever the keyword index retrieved."""
    first = re.search(r"\[([a-z0-9-]+#\d+)\]", body["messages"][0]["content"]).group(1)
    return text_response(f"Here is what the policy says [{first}].")


def test_main_answers_judges_and_prints_the_report(fake, llm, capsys):
    fake.queue(cite_first_extract, claims(("x", True)), cite_first_extract, claims(("y", False)))
    with patch("triage.evals.grounding.LLMClient", return_value=llm):
        assert main(["--limit", "2"]) == 0
    out = capsys.readouterr().out
    assert "Answered: 2 of 2  Not found: 0\nSupported: 1 of 2 (50.0%)  Judge errors: 0\nUnsupported: r02" in out
    assert "Tokens: 100 in, 60 out over 4 calls" in out
