"""Prompt templates live in triage/prompts/*.txt, not in the code (Task 2)."""

from __future__ import annotations

from string import Template

from triage.config import PROMPTS_DIR


class PromptError(Exception):
    pass


def render_prompt(name: str, **variables: str) -> str:
    """Load prompts/<name>.txt and fill in its $variables."""
    # >>> TASK 2
    path = PROMPTS_DIR / f"{name}.txt"
    if not path.exists():
        raise PromptError(f"Unknown prompt '{name}'")
    template = Template(path.read_text())
    try:
        return template.substitute(variables).strip()
    except KeyError as error:
        raise PromptError(f"Missing variable '{error.args[0]}' for prompt '{name}'") from None
    # <<< TASK 2
