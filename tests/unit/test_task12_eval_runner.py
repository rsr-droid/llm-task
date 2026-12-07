"""Task 12: the eval runner"""

import json

from tests.conftest import TEST_SETTINGS
from tests.fake_anthropic import json_response
from triage.evals.golden import GoldenCase
from triage.evals.run_evals import build_report, check_case, evaluate, format_report, main
from triage.llm import LLMClient
from triage.models import TriageResult

CASE = GoldenCase("g01", "msg", "fraud", "high", True)


def _result(**fields):
    base = dict(message_id="g01", status="triaged", category="fraud", urgency="high", needs_escalation=True)
    return TriageResult(**{**base, **fields})


def test_check_case_all_correct():
    result = check_case(CASE, _result())
    assert (result.category_ok, result.urgency_ok, result.escalation_ok, result.passed) == (True, True, True, True)


def test_wrong_urgency_still_passes_but_is_counted():
    result = check_case(CASE, _result(urgency="medium"))
    assert result.passed is True and result.urgency_ok is False


def test_missed_escalation_fails():
    assert check_case(CASE, _result(needs_escalation=False)).passed is False


def test_needs_review_fails_every_check():
    result = check_case(CASE, TriageResult(message_id="g01", status="needs_review", review_reason="invalid_output"))
    assert (result.category_ok, result.urgency_ok, result.escalation_ok) == (False, False, False)


def _case_result(case_id, category, passed, urgency_ok=True):
    case = GoldenCase(case_id, "m", category, "high", True)
    return check_case(
        case, _result(category=category if passed else "payments", urgency="high" if urgency_ok else "low")
    )


def test_report_and_format():
    results = [
        _case_result("g01", "fraud", True),
        _case_result("g02", "fraud", False),
        _case_result("g03", "card_issue", True, urgency_ok=False),
    ]
    report = build_report(results)
    assert (report["cases"], report["passed"], report["failures"]) == (3, 2, ["g02"])
    assert report["by_category"]["fraud"] == {"cases": 2, "passed": 1, "pass_rate": 0.5}
    assert format_report(report) == "\n".join(
        [
            "Cases: 3  Passed: 2  Pass rate: 66.7%",
            "Urgency accuracy: 66.7%",
            "By category:",
            "  card_issue: 1/1 (100.0%)",
            "  fraud: 1/2 (50.0%)",
            "Failures: g02",
        ]
    )


def test_evaluate_calls_triage_for_each_case(fake, llm):
    cases = [CASE, GoldenCase("g10", "msg", "general_enquiry", "low", False)]
    fake.queue(
        json_response(
            {"category": "fraud", "urgency": "high", "account_id": None, "summary": "s", "needs_escalation": True}
        ),
        json_response("broken"),
    )
    results = evaluate(llm, cases)
    assert [r.passed for r in results] == [True, False]


def test_cli_limit_and_json_output(fake, monkeypatch, tmp_path, capsys):
    golden = tmp_path / "golden.jsonl"
    rows = [
        {
            "id": "g1",
            "message": "m",
            "expected_category": "payments",
            "expected_urgency": "low",
            "expected_escalation": False,
        },
        {
            "id": "g2",
            "message": "m",
            "expected_category": "fraud",
            "expected_urgency": "high",
            "expected_escalation": True,
        },
    ]
    golden.write_text("\n".join(json.dumps(r) for r in rows))
    fake.queue(
        json_response(
            {"category": "payments", "urgency": "low", "account_id": None, "summary": "s", "needs_escalation": False}
        )
    )
    monkeypatch.setattr(
        "triage.evals.run_evals.LLMClient", lambda: LLMClient(client=fake.client(), settings=TEST_SETTINGS)
    )
    out = tmp_path / "reports" / "report.json"
    assert main(["--golden", str(golden), "--limit", "1", "--out", str(out)]) == 0
    assert "Cases: 1  Passed: 1  Pass rate: 100.0%" in capsys.readouterr().out
    assert json.loads(out.read_text())["results"][0]["id"] == "g1"
