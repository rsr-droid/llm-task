"""Prompt templates live in triage/prompts/*.txt, not in the code (Task 2)."""

from __future__ import annotations


class PromptError(Exception):
    pass


def render_prompt(name: str, **variables: str) -> str:
    """Load prompts/<name>.txt and fill in its $variables."""
    raise NotImplementedError("Task 2: see TASKS.md")
