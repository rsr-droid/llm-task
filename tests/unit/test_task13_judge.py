"""Task 13: the LLM judge"""

from unittest.mock import patch

from tests.fake_anthropic import json_response, text_response
from triage.evals.golden import GoldenCase
from triage.evals.judge import judge_reply
from triage.evals.run_evals import CaseResult, format_report, judge_replies
from triage.models import JudgeVerdict
from triage.prompts import render_prompt


def test_returns_a_structured_verdict(fake, llm):
    fake.queue(json_response({"passed": True, "score": 5, "reasons": "Clear and safe."}))
    verdict = judge_reply(llm, "How do I unfreeze my card?", "Use the app.")
    assert verdict == JudgeVerdict(passed=True, score=5, reasons="Clear and safe.")


def test_uses_the_judge_model_and_rubric(fake, llm):
    fake.queue(json_response({"passed": False, "score": 2, "reasons": "Vague."}))
    judge_reply(llm, "Question", "Answer")
    request = fake.requests[0]
    assert request["model"] == "claude-fake-judge"
    assert request["messages"][0]["content"] == render_prompt("judge_rubric", message="Question", reply="Answer")
    assert request["output_config"]["format"]["type"] == "json_schema"


def test_malformed_output_is_an_error_verdict_not_a_crash(fake, llm):
    fake.queue(json_response("PASS"))
    verdict = judge_reply(llm, "Q", "A")
    assert (verdict.passed, verdict.score, verdict.error) == (False, 0, "invalid_output")


def test_out_of_range_score_is_an_error_verdict(fake, llm):
    fake.queue(json_response({"passed": True, "score": 9, "reasons": "Great"}))
    assert judge_reply(llm, "Q", "A").error == "invalid_output"


def test_truncated_judge_output_is_an_error_verdict(fake, llm):
    fake.queue(text_response('{"passed": true, "sco', stop_reason="max_tokens"))
    assert judge_reply(llm, "Q", "A").error is not None


def test_judge_pass_rate_excludes_errors(llm):
    cases = [GoldenCase(f"g{i}", "m", "fraud", "high", True) for i in range(3)]
    results = [CaseResult(c.id, "fraud", "fraud", True, True, True, "triaged") for c in cases]
    verdicts = [
        JudgeVerdict(passed=True, score=5, reasons=""),
        JudgeVerdict(passed=False, score=2, reasons=""),
        JudgeVerdict(passed=False, score=0, reasons="", error="invalid_output"),
    ]
    with (
        patch("triage.evals.run_evals.draft_reply", return_value="reply"),
        patch("triage.evals.run_evals.judge_reply", side_effect=verdicts),
    ):
        summary = judge_replies(llm, cases, results)
    assert summary == {"judge_pass_rate": 0.5, "judge_errors": 1}


def test_report_shows_judge_line():
    report = {
        "cases": 1,
        "passed": 1,
        "pass_rate": 1.0,
        "urgency_accuracy": 1.0,
        "by_category": {"fraud": {"cases": 1, "passed": 1, "pass_rate": 1.0}},
        "failures": [],
        "judge_pass_rate": 0.5,
        "judge_errors": 1,
    }
    assert format_report(report).endswith("Judge pass rate: 50.0% (errors: 1)")
