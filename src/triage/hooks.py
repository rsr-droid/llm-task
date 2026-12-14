"""Guardrails in code: block vague escalations and audit every tool call (Task 6)."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import HookMatcher

from triage.sdk_tools import sdk_tool_name  # noqa: F401  (for your code)


async def require_escalation_reason(
    input_data: dict[str, Any], tool_use_id: str | None, context: Any
) -> dict[str, Any]:
    """PreToolUse hook: deny an escalation whose reason is missing or shorter than 10 characters."""
    raise NotImplementedError("Task 6: see TASKS.md")


def make_audit_hook(audit_log: list[dict[str, Any]]):
    """PostToolUse hook factory: append every tool call to audit_log."""

    raise NotImplementedError("Task 6: see TASKS.md")


def build_hooks(audit_log: list[dict[str, Any]]) -> dict[str, list[HookMatcher]]:
    raise NotImplementedError("Task 6: see TASKS.md")
