"""Task 15: comparing prompt versions"""

from unittest.mock import patch

import pytest

from triage.evals.compare import format_comparison, is_regression, run_prompt, summarise
from triage.evals.golden import GoldenCase


def test_summarise():
    s = summarise([0.8, 0.9, 1.0])
    assert (s.mean, s.low, s.high) == (pytest.approx(0.9), 0.8, 1.0)


def test_regression_needs_a_drop_bigger_than_the_threshold():
    assert is_regression([0.9, 0.9], [0.8, 0.8]) is True
    assert is_regression([0.9, 0.9], [0.87, 0.87]) is False
    assert is_regression([0.9, 0.9], [0.95, 0.95]) is False


def test_run_prompt_runs_the_same_cases_each_time(llm):
    cases = [GoldenCase("g1", "m", "fraud", "high", True)]
    with (
        patch("triage.evals.compare.evaluate", return_value=[]) as evaluate,
        patch(
            "triage.evals.compare.build_report",
            side_effect=[{"pass_rate": 1.0}, {"pass_rate": 0.0}, {"pass_rate": 1.0}],
        ),
    ):
        rates = run_prompt(llm, cases, "triage_system_v2", runs=3)
    assert rates == [1.0, 0.0, 1.0]
    assert all(c.args == (llm, cases, "triage_system_v2") for c in evaluate.call_args_list)


def test_runs_must_be_positive(llm):
    with pytest.raises(ValueError):
        run_prompt(llm, [], "triage_system_v1", runs=0)


def test_format_comparison_flags_regression():
    text = format_comparison("v1", [1.0, 0.9], "v2", [0.7, 0.8], threshold=0.05)
    assert text.splitlines() == [
        "v1: mean 95.0% (min 90.0%, max 100.0%) over 2 runs",
        "v2: mean 75.0% (min 70.0%, max 80.0%) over 2 runs",
        "REGRESSION: v2 is 20.0 points below v1",
    ]


def test_format_comparison_no_regression():
    assert format_comparison("v1", [0.9], "v2", [0.9], threshold=0.05).endswith("No regression")
