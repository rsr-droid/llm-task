"""Task 10: the Agent SDK port (unit tests run without calling the API)"""

import json

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

from tests.conftest import TEST_SETTINGS
from triage.sdk_agent import build_options, build_sdk_tools, sdk_tool_name, summarise_run


def test_tool_names_use_the_mcp_prefix():
    assert sdk_tool_name("lookup_account") == "mcp__bank__lookup_account"


def test_every_registry_tool_is_wrapped(registry):
    tools = build_sdk_tools(registry)
    assert [t.name for t in tools] == registry.names()
    lookup = next(t for t in tools if t.name == "lookup_account")
    assert lookup.input_schema == registry.get("lookup_account").input_schema


async def test_wrapped_tool_returns_json_text(registry):
    lookup = next(t for t in build_sdk_tools(registry) if t.name == "lookup_account")
    result = await lookup.handler({"account_id": "ACC-1004"})
    assert json.loads(result["content"][0]["text"])["name"] == "Lena Novak"
    assert not result.get("is_error")


async def test_wrapped_tool_reports_errors(registry):
    lookup = next(t for t in build_sdk_tools(registry) if t.name == "lookup_account")
    result = await lookup.handler({"account_id": "ACC-0000"})
    assert result["is_error"] is True
    assert "No account with ID ACC-0000" in result["content"][0]["text"]


def test_options_for_a_headless_run(registry):
    options = build_options(registry, TEST_SETTINGS)
    assert set(options.mcp_servers) == {"bank"}
    assert options.allowed_tools == [sdk_tool_name(name) for name in registry.names()]
    assert options.tools == []
    assert options.permission_mode == "dontAsk"
    assert options.setting_sources == []
    assert options.max_turns == 8
    assert options.max_budget_usd == 0.50
    assert options.model == "claude-fake"


def _result(**overrides):
    fields = dict(
        subtype="success",
        duration_ms=1200,
        duration_api_ms=1000,
        is_error=False,
        num_turns=3,
        session_id="s1",
        total_cost_usd=0.0042,
        result="Your card is frozen.",
    )
    fields.update(overrides)
    return ResultMessage(**fields)


def _assistant(*blocks):
    return AssistantMessage(content=list(blocks), model="claude-fake")


def test_summarise_run():
    messages = [
        _assistant(ToolUseBlock(id="t1", name="mcp__bank__get_card_status", input={"account_id": "ACC-1002"})),
        _assistant(TextBlock(text="Your card is frozen.")),
        _result(),
    ]
    run = summarise_run(messages)
    assert (run.text, run.num_turns, run.total_cost_usd, run.is_error) == ("Your card is frozen.", 3, 0.0042, False)
    assert run.tool_calls == ["mcp__bank__get_card_status"]


def test_summarise_run_without_a_result_is_an_error():
    run = summarise_run([_assistant(TextBlock(text="Partial"))])
    assert (run.is_error, run.text) == (True, "Partial")


def test_summarise_run_reports_max_turns_errors():
    run = summarise_run([_result(subtype="error_max_turns", is_error=True, result=None)])
    assert run.is_error is True
