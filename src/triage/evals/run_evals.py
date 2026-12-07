"""Run the golden set through triage and report pass rates (Task 12), with optional reply judging (Task 13).

Usage: python -m triage.evals.run_evals [--limit N] [--prompt NAME] [--judge] [--out report.json]
"""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from triage.classify import triage
from triage.evals.golden import GOLDEN_SET, GoldenCase, load_cases
from triage.evals.judge import judge_reply
from triage.llm import LLMClient
from triage.models import TriageResult
from triage.reply import draft_reply

logger = logging.getLogger(__name__)


@dataclass
class CaseResult:
    id: str
    expected_category: str
    actual_category: str | None
    category_ok: bool
    urgency_ok: bool
    escalation_ok: bool
    status: str

    @property
    def passed(self) -> bool:
        return self.category_ok and self.escalation_ok


def check_case(case: GoldenCase, result: TriageResult) -> CaseResult:
    """Deterministic checks for one case. A needs_review result fails every check."""
    # >>> TASK 12
    triaged = result.status == "triaged"
    return CaseResult(
        id=case.id,
        expected_category=case.expected_category,
        actual_category=result.category,
        category_ok=triaged and result.category == case.expected_category,
        urgency_ok=triaged and result.urgency == case.expected_urgency,
        escalation_ok=triaged and result.needs_escalation == case.expected_escalation,
        status=result.status,
    )
    # <<< TASK 12


def evaluate(llm: LLMClient, cases: list[GoldenCase], prompt_name: str = "triage_system_v1") -> list[CaseResult]:
    # >>> TASK 12
    return [check_case(case, triage(llm, case.id, case.message, prompt_name)) for case in cases]
    # <<< TASK 12


def build_report(results: list[CaseResult]) -> dict[str, Any]:
    """Overall and per-category pass rates, urgency accuracy and the IDs of failing cases."""
    # >>> TASK 12
    if not results:
        raise ValueError("No results to report")
    by_category: dict[str, dict[str, Any]] = {}
    for result in results:
        entry = by_category.setdefault(result.expected_category, {"cases": 0, "passed": 0})
        entry["cases"] += 1
        entry["passed"] += int(result.passed)
    for entry in by_category.values():
        entry["pass_rate"] = entry["passed"] / entry["cases"]
    passed = sum(result.passed for result in results)
    return {
        "cases": len(results),
        "passed": passed,
        "pass_rate": passed / len(results),
        "urgency_accuracy": sum(result.urgency_ok for result in results) / len(results),
        "by_category": dict(sorted(by_category.items())),
        "failures": [result.id for result in results if not result.passed],
    }
    # <<< TASK 12


def format_report(report: dict[str, Any]) -> str:
    # >>> TASK 12
    lines = [
        f"Cases: {report['cases']}  Passed: {report['passed']}  Pass rate: {report['pass_rate']:.1%}",
        f"Urgency accuracy: {report['urgency_accuracy']:.1%}",
        "By category:",
    ]
    for category, entry in report["by_category"].items():
        lines.append(f"  {category}: {entry['passed']}/{entry['cases']} ({entry['pass_rate']:.1%})")
    lines.append(f"Failures: {', '.join(report['failures']) or 'none'}")
    if "judge_pass_rate" in report:
        lines.append(f"Judge pass rate: {report['judge_pass_rate']:.1%} (errors: {report['judge_errors']})")
    return "\n".join(lines)
    # <<< TASK 12


def judge_replies(llm: LLMClient, cases: list[GoldenCase], results: list[CaseResult]) -> dict[str, Any]:
    """Draft a reply for every case, judge it, and return the judge pass rate and error count."""
    # >>> TASK 13
    verdicts = []
    for case, result in zip(cases, results):
        reply = draft_reply(llm, case.message, customer_name="Customer", category=result.actual_category or "unknown")
        verdicts.append(judge_reply(llm, case.message, reply))
    scored = [verdict for verdict in verdicts if verdict.error is None]
    return {
        "judge_pass_rate": (sum(verdict.passed for verdict in scored) / len(scored)) if scored else 0.0,
        "judge_errors": len(verdicts) - len(scored),
    }
    # <<< TASK 13


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 12
    parser = argparse.ArgumentParser(description="Run the triage golden set")
    parser.add_argument("--golden", type=Path, default=GOLDEN_SET)
    parser.add_argument("--limit", type=int, default=None, help="Only run the first N cases")
    parser.add_argument("--prompt", default="triage_system_v1", help="Prompt name in triage/prompts")
    parser.add_argument("--judge", action="store_true", help="Also draft and judge a reply for every case")
    parser.add_argument("--out", type=Path, default=None, help="Write the report as JSON to this path")
    args = parser.parse_args(argv)

    cases = load_cases(args.golden)[: args.limit]
    llm = LLMClient()
    results = evaluate(llm, cases, args.prompt)
    report = build_report(results)
    # <<< TASK 12
    # >>> TASK 13 [delete]
    if args.judge:
        report.update(judge_replies(llm, cases, results))
    # <<< TASK 13
    # >>> TASK 12
    print(format_report(report))
    print(f"Tokens: {llm.usage.input_tokens} in, {llm.usage.output_tokens} out over {llm.usage.calls} calls")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({**report, "results": [asdict(r) for r in results]}, indent=2))
    return 0
    # <<< TASK 12


if __name__ == "__main__":
    raise SystemExit(main())
