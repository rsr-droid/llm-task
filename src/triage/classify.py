"""Classifying and extracting fields from customer messages with structured output (Task 3)."""

from __future__ import annotations

import logging

from triage.llm import LLMClient
from triage.models import TriageResult
from triage.repository import TriageRepository

logger = logging.getLogger(__name__)


def triage(llm: LLMClient, message_id: str, message: str, prompt_name: str = "triage_system_v1") -> TriageResult:
    """Classify one message and extract its fields. Never raises on bad model output."""
    raise NotImplementedError("Task 3: see TASKS.md")


def triage_and_store(llm: LLMClient, repo: TriageRepository, message_id: str, message: str) -> TriageResult:
    """Triage one message and save the result."""
    raise NotImplementedError("Task 3: see TASKS.md")
