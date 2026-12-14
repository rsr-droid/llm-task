"""Task 11 (optional): debug an Agent SDK agent. These tests describe the fixed behaviour."""

import inspect

from claude_agent_sdk import (
    AssistantMessage,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from tests.conftest import TEST_SETTINGS
from triage.debug_agent import block_vague_escalations, build_debug_options, check_escalation, collect_answer

READ = ["mcp__bank__lookup_account", "mcp__bank__get_recent_transactions", "mcp__bank__get_card_status"]


def test_read_tools_are_approved_by_their_sdk_names(registry):
    options = build_debug_options(registry, TEST_SETTINGS, "ACC-1001")
    assert set(READ) <= set(options.allowed_tools)
    assert not {"lookup_account", "get_recent_transactions", "get_card_status"} & set(options.allowed_tools)


def test_escalations_reach_the_permission_check(registry):
    options = build_debug_options(registry, TEST_SETTINGS, "ACC-1001")
    assert "mcp__bank__escalate_to_human" not in options.allowed_tools
    assert "escalate_to_human" not in options.allowed_tools
    assert options.permission_mode not in ("dontAsk", "bypassPermissions")


def test_the_agent_can_delegate(registry):
    options = build_debug_options(registry, TEST_SETTINGS, "ACC-1001")
    assert "Agent" in options.tools
    assert "fraud-investigator" in options.agents


async def test_the_permission_check_is_async_and_correct():
    check = check_escalation("ACC-1001")
    assert inspect.iscoroutinefunction(check)
    other = await check("mcp__bank__escalate_to_human", {"account_id": "ACC-1002", "reason": "x" * 20}, None)
    own = await check("mcp__bank__escalate_to_human", {"account_id": "ACC-1001", "reason": "x" * 20}, None)
    assert isinstance(other, PermissionResultDeny) and isinstance(own, PermissionResultAllow)


async def test_vague_or_missing_reasons_are_really_blocked():
    for tool_input in ({"account_id": "ACC-1001", "reason": "fraud"}, {"account_id": "ACC-1001"}):
        result = await block_vague_escalations({"hook_event_name": "PreToolUse", "tool_input": tool_input}, None, None)
        assert result["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
        assert result["hookSpecificOutput"]["permissionDecision"] == "deny"
    specific = {"account_id": "ACC-1001", "reason": "Two disputed £899 LUXEWATCH payments"}
    assert await block_vague_escalations({"hook_event_name": "PreToolUse", "tool_input": specific}, None, None) == {}


def test_the_answer_comes_from_the_whole_run():
    messages = [
        AssistantMessage(content=[TextBlock(text="Let me check your account.")], model="claude-fake"),
        AssistantMessage(
            content=[ToolUseBlock(id="t1", name="mcp__bank__lookup_account", input={"account_id": "ACC-1001"})],
            model="claude-fake",
        ),
        AssistantMessage(content=[TextBlock(text="Your card is active.")], model="claude-fake"),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=3,
            session_id="s1",
            total_cost_usd=0.004,
            result="Your card is active.",
        ),
    ]
    result = collect_answer(messages)
    assert (result.text, result.num_turns, result.total_cost_usd, result.is_error) == (
        "Your card is active.",
        3,
        0.004,
        False,
    )
    assert result.tool_calls == ["mcp__bank__lookup_account"]
