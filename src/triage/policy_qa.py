"""Answering policy questions from retrieved extracts, with citations (Task 21)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Protocol

from triage.llm import LLMClient
from triage.search import Hit
from triage.tools import ToolRegistry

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
    raise NotImplementedError("Task 21: see TASKS.md")


def add_policy_tool(registry: ToolRegistry, index: Index) -> None:
    """Register a search_policies tool so the agent can look things up in the policies."""

    raise NotImplementedError("Task 21: see TASKS.md")
