"""Task 6: hooks"""

from tests.conftest import TEST_SETTINGS
from triage.hooks import make_audit_hook, require_escalation_reason
from triage.options import build_options
from triage.sdk_tools import sdk_tool_name


def _pre(tool_input):
    return {"hook_event_name": "PreToolUse", "tool_name": sdk_tool_name("escalate_to_human"), "tool_input": tool_input}


async def test_blocks_escalation_without_a_proper_reason():
    output = await require_escalation_reason(_pre({"account_id": "ACC-1001", "reason": "fraud"}), "t1", None)
    decision = output["hookSpecificOutput"]
    assert decision["hookEventName"] == "PreToolUse"
    assert decision["permissionDecision"] == "deny"
    assert "at least 10 characters" in decision["permissionDecisionReason"]


async def test_allows_escalation_with_a_reason():
    output = await require_escalation_reason(
        _pre({"account_id": "ACC-1001", "reason": "Two card payments the customer didn't make"}), "t1", None
    )
    assert output == {}


async def test_audit_hook_records_every_call():
    log = []
    audit = make_audit_hook(log)
    await audit(
        {
            "hook_event_name": "PostToolUse",
            "tool_name": "mcp__bank__lookup_account",
            "tool_input": {"account_id": "ACC-1001"},
        },
        "t1",
        None,
    )
    assert log == [{"tool": "mcp__bank__lookup_account", "input": {"account_id": "ACC-1001"}}]


def test_hooks_are_wired_into_the_options(registry):
    options = build_options(registry, TEST_SETTINGS, audit_log=[])
    [pre] = options.hooks["PreToolUse"]
    [post] = options.hooks["PostToolUse"]
    assert pre.matcher == sdk_tool_name("escalate_to_human")
    assert pre.hooks == [require_escalation_reason]
    assert post.matcher is None and len(post.hooks) == 1


async def test_a_missing_or_non_text_reason_is_denied_not_a_crash():
    for tool_input in ({"account_id": "ACC-1001"}, {"account_id": "ACC-1001", "reason": 42}):
        output = await require_escalation_reason(_pre(tool_input), "t1", None)
        assert output["hookSpecificOutput"]["permissionDecision"] == "deny"
