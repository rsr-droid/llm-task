"""Classifying and extracting fields from customer messages with structured output (Task 3)."""

from __future__ import annotations

import logging

from pydantic import ValidationError

from triage.llm import LLMClient
from triage.models import TriageOutput, TriageResult
from triage.prompts import render_prompt
from triage.repository import TriageRepository

logger = logging.getLogger(__name__)


def triage(llm: LLMClient, message_id: str, message: str, prompt_name: str = "triage_system_v1") -> TriageResult:
    """Classify one message and extract its fields. Never raises on bad model output."""
    # >>> TASK 3
    try:
        response = llm.client.messages.parse(
            model=llm.settings.model,
            max_tokens=llm.settings.max_tokens,
            system=render_prompt(prompt_name),
            messages=[{"role": "user", "content": message}],
            output_format=TriageOutput,
        )
    except ValidationError:
        logger.warning(f"Invalid triage output for {message_id}")
        return TriageResult(message_id=message_id, status="needs_review", review_reason="invalid_output")
    llm.record_usage(response)
    output = response.parsed_output
    if response.stop_reason != "end_turn" or output is None:
        return TriageResult(
            message_id=message_id, status="needs_review", review_reason=f"stop_reason={response.stop_reason}"
        )
    return TriageResult(message_id=message_id, status="triaged", **output.model_dump())
    # <<< TASK 3


def triage_and_store(llm: LLMClient, repo: TriageRepository, message_id: str, message: str) -> TriageResult:
    """Triage one message and save the result."""
    # >>> TASK 3
    result = triage(llm, message_id, message)
    repo.save(result)
    return result
    # <<< TASK 3
