"""Guardrails in code: block vague escalations and audit every tool call (Task 6)."""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import HookMatcher

from triage.sdk_tools import sdk_tool_name


async def require_escalation_reason(
    input_data: dict[str, Any], tool_use_id: str | None, context: Any
) -> dict[str, Any]:
    """PreToolUse hook: deny an escalation whose reason is missing or shorter than 10 characters."""
    # >>> TASK 6
    reason = input_data.get("tool_input", {}).get("reason")
    if not isinstance(reason, str) or len(reason.strip()) < 10:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "Escalations need a specific reason of at least 10 characters.",
            }
        }
    return {}
    # <<< TASK 6


def make_audit_hook(audit_log: list[dict[str, Any]]):
    """PostToolUse hook factory: append every tool call to audit_log."""

    # >>> TASK 6
    async def audit(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
        audit_log.append({"tool": input_data.get("tool_name"), "input": input_data.get("tool_input")})
        return {}

    return audit
    # <<< TASK 6


def build_hooks(audit_log: list[dict[str, Any]]) -> dict[str, list[HookMatcher]]:
    # >>> TASK 6
    return {
        "PreToolUse": [HookMatcher(matcher=sdk_tool_name("escalate_to_human"), hooks=[require_escalation_reason])],
        "PostToolUse": [HookMatcher(hooks=[make_audit_hook(audit_log)])],
    }
    # <<< TASK 6
    