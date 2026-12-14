"""Checking that policy answers are supported by the extracts they cite (Task 24).

Usage: python -m triage.evals.grounding [--limit N] [--k 3] [--min-score 0.1]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

from triage.evals.retrieval import RetrievalCase, load_retrieval_cases
from triage.llm import LLMClient
from triage.policy_qa import NOT_FOUND, Index, PolicyAnswer, answer_policy_question
from triage.prompts import render_prompt


class ClaimCheck(BaseModel):
    claim: str
    supported: bool


class GroundingOutput(BaseModel):
    """What the judge model returns: every factual claim in the answer, and whether the extracts support it."""

    claims: list[ClaimCheck]


@dataclass
class GroundingVerdict:
    supported: bool
    unsupported: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class GroundingResult:
    id: str
    status: str  # "not_found", "supported", "unsupported" or "error"
    unsupported: list[str] = field(default_factory=list)


def check_grounding(llm: LLMClient, question: str, answer: PolicyAnswer) -> GroundingVerdict:
    """Ask the judge whether every claim in the answer is supported by the extracts it cites. Never raises on bad
    judge output."""
    # >>> TASK 24
    if answer.text == NOT_FOUND:
        raise ValueError("Nothing to check: the answer is not-found")
    by_id = {hit.chunk.id: hit.chunk for hit in answer.hits}
    extracts = "\n\n".join(f"[{cid}]\n{by_id[cid].text}" for cid in answer.citations if cid in by_id)
    try:
        response = llm.client.messages.parse(
            model=llm.settings.judge_model,
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": render_prompt(
                        "grounding_judge", question=question, extracts=extracts, answer=answer.text
                    ),
                }
            ],
            output_format=GroundingOutput,
        )
    except ValidationError:
        return GroundingVerdict(False, error="invalid_output")
    llm.record_usage(response)
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        return GroundingVerdict(False, error=f"stop_reason={response.stop_reason}")
    claims = response.parsed_output.claims
    if not claims:
        return GroundingVerdict(False, error="no_claims")
    unsupported = [c.claim for c in claims if not c.supported]
    return GroundingVerdict(not unsupported, unsupported)
    # <<< TASK 24


def evaluate_grounding(
    llm: LLMClient, index: Index, cases: list[RetrievalCase], k: int = 3, min_score: float = 0.3
) -> list[GroundingResult]:
    """Answer each case's question (Task 21) and check every answer that isn't not-found."""
    # >>> TASK 24
    results = []
    for case in cases:
        answer = answer_policy_question(llm, index, case.question, k=k, min_score=min_score)
        if answer.text == NOT_FOUND:
            results.append(GroundingResult(case.id, "not_found"))
            continue
        verdict = check_grounding(llm, case.question, answer)
        if verdict.error:
            status = "error"
        else:
            status = "supported" if verdict.supported else "unsupported"
        results.append(GroundingResult(case.id, status, verdict.unsupported))
    return results
    # <<< TASK 24


def build_grounding_report(results: list[GroundingResult]) -> dict[str, Any]:
    # >>> TASK 24
    if not results:
        raise ValueError("No results to report")
    count = {s: sum(r.status == s for r in results) for s in ("not_found", "supported", "unsupported", "error")}
    judged = count["supported"] + count["unsupported"]
    return {
        "cases": len(results),
        "answered": len(results) - count["not_found"],
        "not_found": count["not_found"],
        "judged": judged,
        "supported": count["supported"],
        "errors": count["error"],
        "support_rate": count["supported"] / judged if judged else 0.0,
        "unsupported_ids": [r.id for r in results if r.status == "unsupported"],
    }
    # <<< TASK 24


def format_grounding_report(report: dict[str, Any]) -> str:
    # >>> TASK 24
    return "\n".join(
        [
            f"Answered: {report['answered']} of {report['cases']}  Not found: {report['not_found']}",
            f"Supported: {report['supported']} of {report['judged']} ({report['support_rate']:.1%})  "
            f"Judge errors: {report['errors']}",
            f"Unsupported: {', '.join(report['unsupported_ids']) or 'none'}",
        ]
    )
    # <<< TASK 24


def main(argv: list[str] | None = None) -> int:
    # >>> TASK 24
    from triage.search import KeywordIndex, chunk_all, load_policies

    parser = argparse.ArgumentParser(description="Check that policy answers are supported by their citations")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--min-score", type=float, default=0.1)
    args = parser.parse_args(argv)
    index = KeywordIndex()
    index.add(chunk_all(load_policies()))
    cases = load_retrieval_cases()[: args.limit]
    llm = LLMClient()
    results = evaluate_grounding(llm, index, cases, k=args.k, min_score=args.min_score)
    print(format_grounding_report(build_grounding_report(results)))
    print(f"Tokens: {llm.usage.input_tokens} in, {llm.usage.output_tokens} out over {llm.usage.calls} calls")
    return 0
    # <<< TASK 24


if __name__ == "__main__":
    raise SystemExit(main())
