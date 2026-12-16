"""Task 0 (warm-up): a basic agent with one tool you write yourself"""

import pytest
from claude_agent_sdk import ClaudeAgentOptions

from tests.conftest import TEST_SETTINGS
from tests.fake_sdk import result, text, tool_call
from triage.warmup import BRANCH_HOURS, WARMUP_SYSTEM, ask, make_opening_hours_tool, warmup_options


def test_tool_has_a_name_description_and_schema():
    hours_tool = make_opening_hours_tool()
    assert hours_tool.name == "get_opening_hours"
    assert "open" in hours_tool.description.lower()
    assert hours_tool.input_schema == {"branch": str}


async def test_tool_returns_a_known_branchs_hours_ignoring_case_and_spaces():
    hours = await make_opening_hours_tool().handler({"branch": "  LONDON "})
    assert hours == {"content": [{"type": "text", "text": f"London: {BRANCH_HOURS['london']}"}]}
    assert "is_error" not in hours


async def test_unknown_branch_is_an_error_result_not_an_exception():
    hours = await make_opening_hours_tool().handler({"branch": "Leeds"})
    assert hours["is_error"] is True
    assert hours["content"][0]["text"] == "Unknown branch: Leeds. Known branches: Edinburgh, London, Manchester"


def test_options_lock_the_agent_to_its_one_tool():
    options = warmup_options(TEST_SETTINGS)
    assert isinstance(options, ClaudeAgentOptions)
    assert list(options.mcp_servers) == ["branches"]
    assert options.tools == []
    assert options.allowed_tools == ["mcp__branches__get_opening_hours"]
    assert options.permission_mode == "dontAsk"
    assert options.setting_sources == []
    assert options.max_turns == 3
    assert options.system_prompt == WARMUP_SYSTEM
    assert options.model == TEST_SETTINGS.model


async def test_ask_returns_the_final_answer(fake_run):
    fake_run.add(
        [
            tool_call("mcp__branches__get_opening_hours", branch="Edinburgh"),
            text("It's open 10:00 to 14:00 on Saturday."),
            result("It's open 10:00 to 14:00 on Saturday.", num_turns=2),
        ]
    )
    answer = await ask("When is Edinburgh open on Saturday?", TEST_SETTINGS)
    assert answer == "It's open 10:00 to 14:00 on Saturday."
    prompt, options = fake_run.calls[0]
    assert prompt == "When is Edinburgh open on Saturday?"
    assert options.allowed_tools == ["mcp__branches__get_opening_hours"]


@pytest.mark.parametrize(
    "messages",
    [[text("Let me check.")], [result("", is_error=True, subtype="error_max_turns")]],
    ids=["no result", "error result"],
)
async def test_ask_raises_when_the_run_fails(fake_run, messages):
    fake_run.add(messages)
    with pytest.raises(RuntimeError, match="The agent run failed"):
        await ask("When is London open?", TEST_SETTINGS)
