"""Subagents on the Agent SDK: specialists the main agent can hand work to (Task 9)."""

from __future__ import annotations

import dataclasses  # noqa: F401  (for your code)
from dataclasses import dataclass, field
from typing import Any

from claude_agent_sdk import (  # noqa: F401  (for your code)
    AgentDefinition,
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    SubagentStopHookInput,
    ToolUseBlock,
)

from triage import runner  # noqa: F401  (for your code)
from triage.agent import summarise_run  # noqa: F401  (for your code)
from triage.config import Settings
from triage.options import build_options  # noqa: F401  (for your code)
from triage.prompts import render_prompt  # noqa: F401  (for your code)
from triage.sdk_tools import sdk_tool_name  # noqa: F401  (for your code)
from triage.tools import ToolRegistry

AGENT_TOOL = "Agent"
SUBAGENT_MODEL = "haiku"


@dataclass(frozen=True)
class SubagentSpec:
    name: str
    description: str
    prompt_name: str
    tools: list[str]
    max_turns: int = 4


SUBAGENTS = [
    SubagentSpec(
        name="fraud-investigator",
        description=(
            "Investigates possibly unauthorised payments on one account and reports which look suspicious and why. "
            "Give it the account ID and what the customer said about the payments."
        ),
        prompt_name="subagent_fraud_investigator",
        tools=["lookup_account", "get_recent_transactions"],
    ),
    SubagentSpec(
        name="card-specialist",
        description=(
            "Checks whether a customer's card is active, frozen or reported lost, and what that means for their "
            "question. Give it the account ID and the question."
        ),
        prompt_name="subagent_card_specialist",
        tools=["lookup_account", "get_card_status"],
        max_turns=3,
    ),
    # >>> TASK 9b [delete]
    SubagentSpec(
        name="disputes-specialist",
        description=(
            "Looks into a payment the customer recognises but disputes: a wrong amount, a duplicate charge, a fee "
            "they think is wrong, or a refund that hasn't arrived. Not for payments the customer says they didn't "
            "make; those go to the fraud investigator. Give it the account ID, the payment and what the customer said."
        ),
        prompt_name="subagent_disputes_specialist",
        tools=["lookup_account", "get_recent_transactions"],
        max_turns=3,
    ),
    # <<< TASK 9b
]


@dataclass
class OrchestratorSummary:
    text: str
    num_turns: int
    total_cost_usd: float | None
    is_error: bool
    delegations: list[str] = field(default_factory=list)
    subagent_tool_calls: list[str] = field(default_factory=list)
    main_tool_calls: list[str] = field(default_factory=list)      # new


def build_agent_definitions(specs: list[SubagentSpec] | None = None) -> dict[str, AgentDefinition]:
    """One AgentDefinition per spec, keyed by the spec's name."""
    return {
        spec.name: AgentDefinition(
            description=spec.description,
            prompt=render_prompt(spec.prompt_name),
            tools=[sdk_tool_name(name) for name in spec.tools],
            model=SUBAGENT_MODEL,
            maxTurns=spec.max_turns
        ) for spec in (SUBAGENTS if specs is None else specs)
        }

def make_subagent_stop_hook(subagent_log: list[dict[str, Any]]):
    """SubagentStop hook factory: record which subagent finished and its final message."""

    async def on_subagent_stop(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> SubagentStopHookInput:
        subagent_log.append({"agent": input_data.get("agent_type"), "report": input_data.get("last_assistant_message")})
        return {}

    return on_subagent_stop


def build_orchestrator_options(
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
    prompt_name: str = "orchestrator_system",
) -> ClaudeAgentOptions:
    """Task 3's options, plus the subagents, the Agent tool to start them, and a SubagentStop hook."""
    options = build_options(registry, settings, audit_log, prompt_name=prompt_name)
    hooks = dict(options.hooks or {})
    hooks["SubagentStop"] = [
        HookMatcher(hooks=[make_subagent_stop_hook(subagent_log if subagent_log is not None else [])])
    ]
    return dataclasses.replace(
        options,
        tools=[AGENT_TOOL],
        allowed_tools=[*options.allowed_tools, AGENT_TOOL],
        agents=build_agent_definitions(),
        env={**options.env, "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"},
        hooks=hooks,
    )

def summarise_orchestrator_run(messages: list[Any]) -> OrchestratorSummary:
    """Task 1's summary, plus who the main agent delegated to and which tools ran inside subagents."""
    base = summarise_run(messages)
    delegations: list[str] = []
    subagent_tool_calls: list[str] = []
    main_tool_calls: list[str] = []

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
            else:                                   # new: main agent's own tool call
                main_tool_calls.append(block.name)
                
    return OrchestratorSummary(
        base.text, base.num_turns, base.total_cost_usd, base.is_error, delegations, subagent_tool_calls, main_tool_calls
        )
    

async def run_orchestrator(
    prompt: str,
    registry: ToolRegistry,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
    subagent_log: list[dict[str, Any]] | None = None,
) -> OrchestratorSummary:
    options = build_orchestrator_options(registry, settings, audit_log, subagent_log)
    return summarise_orchestrator_run(await runner.run(prompt, options))