"""Task 9: subagents on the Agent SDK"""

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

from tests.conftest import TEST_SETTINGS
from triage.options import build_options
from triage.prompts import render_prompt
from triage.sdk_tools import sdk_tool_name
from triage.subagents import (
    SUBAGENTS,
    build_agent_definitions,
    build_orchestrator_options,
    make_subagent_stop_hook,
    run_orchestrator,
    summarise_orchestrator_run,
)


def test_one_definition_per_subagent():
    definitions = build_agent_definitions()
    assert list(definitions)[:2] == ["fraud-investigator", "card-specialist"]
    investigator = definitions["fraud-investigator"]
    assert investigator.description == SUBAGENTS[0].description
    assert investigator.prompt == render_prompt("subagent_fraud_investigator")
    assert investigator.tools == ["mcp__bank__lookup_account", "mcp__bank__get_recent_transactions"]
    assert investigator.model == "haiku"
    assert investigator.maxTurns == 4
    assert definitions["card-specialist"].maxTurns == 3


def test_subagents_cant_escalate():
    for definition in build_agent_definitions().values():
        assert sdk_tool_name("escalate_to_human") not in definition.tools
        assert "Agent" not in definition.tools


def test_orchestrator_options_extend_task_3(registry):
    base = build_options(registry, TEST_SETTINGS)
    options = build_orchestrator_options(registry, TEST_SETTINGS)
    assert options.tools == ["Agent"]
    assert options.allowed_tools == base.allowed_tools + ["Agent"]
    assert {"fraud-investigator", "card-specialist"} <= set(options.agents)
    assert options.env["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"] == "1"
    assert options.system_prompt == render_prompt("orchestrator_system")
    assert set(options.mcp_servers) == {"bank"}
    for name in ("permission_mode", "setting_sources", "max_turns", "max_budget_usd", "model"):
        assert getattr(options, name) == getattr(base, name), name


def test_orchestrator_keeps_task_6_hooks_and_adds_subagent_stop(registry):
    base = build_options(registry, TEST_SETTINGS)
    options = build_orchestrator_options(registry, TEST_SETTINGS)
    for event, matchers in (base.hooks or {}).items():
        assert [m.matcher for m in options.hooks[event]] == [m.matcher for m in matchers]
    assert len(options.hooks["SubagentStop"]) == 1


async def test_subagent_stop_hook_logs_the_report():
    log = []
    hook = make_subagent_stop_hook(log)
    result = await hook(
        {
            "hook_event_name": "SubagentStop",
            "agent_type": "fraud-investigator",
            "agent_id": "a1",
            "last_assistant_message": "Two payments look unauthorised.",
        },
        None,
        None,
    )
    assert result == {}
    assert log == [{"agent": "fraud-investigator", "report": "Two payments look unauthorised."}]


def _assistant(*blocks, parent=None):
    return AssistantMessage(content=list(blocks), model="claude-fake", parent_tool_use_id=parent)


def test_summary_separates_delegations_from_subagent_tool_calls():
    messages = [
        _assistant(ToolUseBlock(id="t1", name="mcp__bank__lookup_account", input={"account_id": "ACC-1001"})),
        _assistant(
            ToolUseBlock(id="t2", name="Agent", input={"subagent_type": "fraud-investigator", "prompt": "Check"})
        ),
        _assistant(
            ToolUseBlock(id="t3", name="mcp__bank__get_recent_transactions", input={"account_id": "ACC-1001"}),
            parent="t2",
        ),
        _assistant(TextBlock(text="Two payments look unauthorised."), parent="t2"),
        _assistant(ToolUseBlock(id="t4", name="Task", input={"subagent_type": "card-specialist", "prompt": "Card?"})),
        _assistant(TextBlock(text="I've escalated this to our fraud team.")),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=4,
            session_id="s1",
            total_cost_usd=0.01,
            result="I've escalated this to our fraud team.",
        ),
    ]
    summary = summarise_orchestrator_run(messages)
    assert summary.delegations == ["fraud-investigator", "card-specialist"]
    assert summary.subagent_tool_calls == ["mcp__bank__get_recent_transactions"]
    assert (summary.text, summary.num_turns, summary.total_cost_usd, summary.is_error) == (
        "I've escalated this to our fraud team.",
        4,
        0.01,
        False,
    )


async def test_run_orchestrator_uses_the_runner(fake_run, registry):
    fake_run.add(
        [
            _assistant(ToolUseBlock(id="t2", name="Agent", input={"subagent_type": "fraud-investigator"})),
            _assistant(TextBlock(text="Passed to our fraud team.")),
            ResultMessage(
                subtype="success",
                duration_ms=1,
                duration_api_ms=1,
                is_error=False,
                num_turns=2,
                session_id="s1",
                total_cost_usd=0.01,
                result="Passed to our fraud team.",
            ),
        ]
    )
    summary = await run_orchestrator("Account: ACC-1001\nTwo payments", registry, TEST_SETTINGS)
    assert (summary.text, summary.delegations) == ("Passed to our fraud team.", ["fraud-investigator"])
    assert fake_run.calls[0][1].tools == ["Agent"]
