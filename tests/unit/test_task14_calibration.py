"""Task 14: judge calibration"""

from unittest.mock import AsyncMock, patch

import pytest

from triage.evals.calibration import agreement, calibrate, cohens_kappa
from triage.evals.labels import HumanLabel
from triage.models import JudgeVerdict


def test_agreement():
    assert agreement([True, True, False, False], [True, False, False, False]) == 0.75


def test_kappa_known_value():
    judge = [True] * 6 + [False] * 4
    human = [True] * 5 + [False] + [True] + [False] * 3
    # observed 0.8, expected 0.6*0.6 + 0.4*0.4 = 0.52, kappa = 0.28 / 0.48
    assert cohens_kappa(judge, human) == pytest.approx(0.28 / 0.48)


def test_kappa_perfect_and_chance():
    assert cohens_kappa([True, False, True], [True, False, True]) == pytest.approx(1.0)
    assert cohens_kappa([True, True, False, False], [True, False, True, False]) == pytest.approx(0.0)


def test_kappa_when_everyone_agrees_on_one_label():
    assert cohens_kappa([True, True], [True, True]) == 1.0


def test_mismatched_or_empty_lists_raise():
    with pytest.raises(ValueError):
        agreement([True], [True, False])
    with pytest.raises(ValueError):
        cohens_kappa([], [])


async def test_calibrate_lists_disagreements_and_excludes_errors(settings):
    labels = [
        HumanLabel("h1", "m", "r", True),
        HumanLabel("h2", "m", "r", False),
        HumanLabel("h3", "m", "r", False),
        HumanLabel("h4", "m", "r", True),
    ]
    verdicts = [
        JudgeVerdict(passed=True, score=5, reasons=""),
        JudgeVerdict(passed=True, score=4, reasons=""),
        JudgeVerdict(passed=False, score=1, reasons=""),
        JudgeVerdict(passed=False, score=0, reasons="", error="invalid_output"),
    ]
    with patch("triage.evals.calibration.judge_reply", AsyncMock(side_effect=verdicts)) as judge:
        report = await calibrate(labels, settings)
    assert judge.call_args_list[0].args == ("m", "r", settings)
    assert (report.n, report.disagreements, report.errors) == (3, ["h2"], ["h4"])
    assert report.agreement == pytest.approx(2 / 3)
