"""Answering policy questions from retrieved extracts, with citations (Task 21)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from triage.llm import LLMClient
from triage.prompts import render_prompt
from triage.search import Hit
from triage.tools import Tool, ToolError, ToolRegistry

logger = logging.getLogger(__name__)
NOT_FOUND = "I couldn't find that in our policies."
CITATION = re.compile(r"\[([a-z0-9-]+#\d+)\]")


class Index(Protocol):
    def search(self, query: str, k: int = 3, min_score: float = 0.0) -> list[Hit]: ...


@dataclass
class PolicyAnswer:
    text: str
    citations: list[str] = field(default_factory=list)
    hits: list[Hit] = field(default_factory=list)


def answer_policy_question(
    llm: LLMClient, index: Index, question: str, k: int = 3, min_score: float = 0.3
) -> PolicyAnswer:
    """Retrieve extracts, ask Claude to answer only from them, and keep only citations to retrieved extracts."""
    # >>> TASK 21
    hits = index.search(question, k=k, min_score=min_score)
    if not hits:
        return PolicyAnswer(NOT_FOUND)
    context = "\n\n".join(f"[{hit.chunk.id}]\n{hit.chunk.text}" for hit in hits)
    completion = llm.complete(
        render_prompt("policy_qa_user", context=context, question=question), system=render_prompt("policy_qa_system")
    )
    text = completion.text.strip()
    if text == NOT_FOUND:
        return PolicyAnswer(NOT_FOUND, hits=hits)
    retrieved = {hit.chunk.id for hit in hits}
    citations = list(dict.fromkeys(c for c in CITATION.findall(text) if c in retrieved))
    if not citations:
        logger.warning("Uncited answer replaced with not-found")
        return PolicyAnswer(NOT_FOUND, hits=hits)
    return PolicyAnswer(text, citations, hits)
    # <<< TASK 21


def add_policy_tool(registry: ToolRegistry, index: Index) -> None:
    """Register a search_policies tool so the agent can look things up in the policies."""

    # >>> TASK 21
    def search_policies(query: str, k: int = 3) -> dict[str, Any]:
        if not query.strip():
            raise ToolError("query must not be empty")
        hits = index.search(query, k=max(1, min(k, 5)))
        return {
            "results": [
                {"id": h.chunk.id, "policy": h.chunk.policy, "text": h.chunk.text, "score": round(h.score, 3)}
                for h in hits
            ]
        }

    registry.register(
        Tool(
            name="search_policies",
            description=(
                "Search Northgate Bank's policies (cards, fraud refunds, fees, limits, app access). Returns extracts "
                "with IDs; cite the ID in square brackets when you use one, for example [card-freezing#1]."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "What to look up, in plain words"},
                    "k": {"type": "integer", "description": "How many extracts, 1 to 5", "default": 3},
                },
                "required": ["query"],
            },
            func=search_policies,
        )
    )
    # <<< TASK 21
