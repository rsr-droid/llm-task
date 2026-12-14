"""Task 3: lock the agent down for a headless service"""

from triage.options import build_options
from triage.prompts import render_prompt
from triage.sdk_tools import sdk_tool_name


def test_options_for_a_headless_run(registry, settings):
    options = build_options(registry, settings)
    assert set(options.mcp_servers) == {"bank"}
    assert options.tools == []
    assert options.allowed_tools == [sdk_tool_name(name) for name in registry.names()]
    assert options.permission_mode == "dontAsk"
    assert options.setting_sources == []
    assert (options.max_turns, options.max_budget_usd) == (8, 0.50)
    assert options.model == "claude-fake"
    assert options.system_prompt == render_prompt("agent_system")


def test_another_system_prompt_can_be_chosen(registry, settings):
    options = build_options(registry, settings, prompt_name="orchestrator_system")
    assert options.system_prompt == render_prompt("orchestrator_system")
