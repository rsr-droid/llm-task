"""The orchestrator and its subagents on the Claude Agent SDK (Task 24)."""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import AgentDefinition, AssistantMessage, ClaudeAgentOptions, HookMatcher, ToolUseBlock, query

from triage.config import Settings
from triage.prompts import render_prompt
from triage.sdk_agent import build_options, sdk_tool_name, summarise_run
from triage.subagents import SUBAGENTS, SubagentSpec
from triage.tools import ToolRegistry

AGENT_TOOL = "Agent"
SUBAGENT_MODEL = "haiku"


@dataclass
class SdkOrchestratorResult:
    text: str
    num_turns: int
    total_cost_usd: float | None
    is_error: bool
    delegations: list[str] = field(default_factory=list)
    subagent_tool_calls: list[str] = field(default_factory=list)


def build_agent_definitions(specs: list[SubagentSpec] | None = None) -> dict[str, AgentDefinition]:
    """One AgentDefinition per spec, keyed by the spec's name."""
    # >>> TASK 24
    return {
        spec.name: AgentDefinition(
            description=spec.description,
            prompt=render_prompt(spec.prompt_name),
            tools=[sdk_tool_name(name) for name in spec.tools],
            model=SUBAGENT_MODEL,
            maxTurns=spec.max_turns,
        )
        for spec in (SUBAGENTS if specs is None else specs)
    }
    # <<< TASK 24


def make_subagent_stop_hook(subagent_log: list[dict[str, Any]]):
    """SubagentStop hook factory: record which subagent finished and its final message."""

    # >>> TASK 24
    async def on_subagent_stop(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
        subagent_log.append({"agent": input_data.get("agent_type"), "report": input_data.get("last_assistant_message")})
        return {}

    return on_subagent_stop
    # <<< TASK 24


def build_orchestrator_options(
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
) -> ClaudeAgentOptions:
    """Task 10's options, plus the subagents, the Agent tool to call them, and a SubagentStop hook."""
    # >>> TASK 24
    options = build_options(registry, settings, audit_log)
    hooks = dict(options.hooks or {})
    hooks["SubagentStop"] = [
        HookMatcher(hooks=[make_subagent_stop_hook(subagent_log if subagent_log is not None else [])])
    ]
    return dataclasses.replace(
        options,
        system_prompt=render_prompt("orchestrator_system"),
        tools=[AGENT_TOOL],
        allowed_tools=[*options.allowed_tools, AGENT_TOOL],
        agents=build_agent_definitions(),
        env={**options.env, "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"},
        hooks=hooks,
    )
    # <<< TASK 24


def summarise_orchestrator_run(messages: list[Any]) -> SdkOrchestratorResult:
    """Task 10's summary, plus which subagents the main agent called and which tools they used."""
    # >>> TASK 24
    base = summarise_run(messages)
    delegations: list[str] = []
    subagent_tool_calls: list[str] = []
    for message in messages:
        if not isinstance(message, AssistantMessage):
            continue
        for block in message.content:
            if not isinstance(block, ToolUseBlock):
                continue
            if message.parent_tool_use_id:
                subagent_tool_calls.append(block.name)
            elif block.name in (AGENT_TOOL, "Task"):
                delegations.append(block.input.get("subagent_type", ""))
    return SdkOrchestratorResult(
        base.text, base.num_turns, base.total_cost_usd, base.is_error, delegations, subagent_tool_calls
    )
    # <<< TASK 24


async def run_sdk_orchestrator(
    prompt: str,
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
) -> SdkOrchestratorResult:
    # >>> TASK 24
    options = build_orchestrator_options(registry, settings, audit_log, subagent_log)
    return summarise_orchestrator_run([message async for message in query(prompt=prompt, options=options)])
    # <<< TASK 24
