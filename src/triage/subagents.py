"""An orchestrator agent that delegates to specialist subagents, on the Messages API (Task 23)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from triage.agent import AgentResult, run_agent
from triage.llm import LLMClient
from triage.prompts import render_prompt
from triage.tools import Tool, ToolError, ToolRegistry

logger = logging.getLogger(__name__)

DELEGATE = "delegate"
MAIN_AGENT_ONLY = {"escalate_to_human", DELEGATE}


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
]


@dataclass
class SubagentRun:
    agent: str
    task: str
    result: AgentResult
    input_tokens: int
    output_tokens: int


@dataclass
class OrchestratorResult:
    text: str
    stop_reason: str
    main: AgentResult
    subagent_runs: list[SubagentRun] = field(default_factory=list)


def subagent_registry(registry: ToolRegistry, spec: SubagentSpec) -> ToolRegistry:
    """A registry with only the spec's tools, in the spec's order."""
    # >>> TASK 23
    forbidden = [name for name in spec.tools if name in MAIN_AGENT_ONLY]
    if forbidden:
        raise ValueError(f"Subagent {spec.name} can't have {', '.join(forbidden)}")
    return ToolRegistry([registry.get(name) for name in spec.tools])
    # <<< TASK 23


def run_subagent(llm: LLMClient, registry: ToolRegistry, spec: SubagentSpec, task: str) -> AgentResult:
    """Run one subagent on a fresh conversation containing only the task."""
    # >>> TASK 23
    return run_agent(
        llm,
        subagent_registry(registry, spec),
        task,
        system=render_prompt(spec.prompt_name),
        max_turns=spec.max_turns,
    )
    # <<< TASK 23


def build_delegate_tool(
    llm: LLMClient, registry: ToolRegistry, specs: list[SubagentSpec], runs: list[SubagentRun]
) -> Tool:
    """The tool the main agent calls to hand a task to a subagent. Each run is appended to runs."""
    # >>> TASK 23
    by_name = {spec.name: spec for spec in specs}

    def delegate(agent: str, task: str) -> dict[str, Any]:
        if agent not in by_name:
            raise ToolError(f"Unknown subagent: {agent}")
        if not task.strip():
            raise ToolError("task must not be empty")
        spec = by_name[agent]
        before = (llm.usage.input_tokens, llm.usage.output_tokens)
        result = run_subagent(llm, registry, spec, task)
        runs.append(
            SubagentRun(agent, task, result, llm.usage.input_tokens - before[0], llm.usage.output_tokens - before[1])
        )
        logger.info(f"Subagent {agent} finished: {result.stop_reason} after {result.turns} turns")
        if result.stop_reason == "max_turns":
            raise ToolError(f"{agent} did not finish within {spec.max_turns} turns")
        return {"agent": agent, "report": result.text}

    lines = "\n".join(f"- {spec.name}: {spec.description}" for spec in specs)
    return Tool(
        name=DELEGATE,
        description=(
            "Hand a focused task to a specialist subagent and get its report back. The subagent can't see this "
            f"conversation, so put the account ID and everything it needs in the task. Subagents:\n{lines}"
        ),
        input_schema={
            "type": "object",
            "properties": {
                "agent": {"type": "string", "enum": [spec.name for spec in specs]},
                "task": {"type": "string", "description": "What the subagent should find out, with the account ID"},
            },
            "required": ["agent", "task"],
        },
        func=delegate,
    )
    # <<< TASK 23


def run_orchestrator(
    llm: LLMClient,
    registry: ToolRegistry,
    user_message: str,
    specs: list[SubagentSpec] | None = None,
    max_turns: int = 8,
) -> OrchestratorResult:
    """Run the main agent with every registry tool plus delegate."""
    # >>> TASK 23
    runs: list[SubagentRun] = []
    delegate = build_delegate_tool(llm, registry, SUBAGENTS if specs is None else specs, runs)
    main_registry = ToolRegistry([registry.get(name) for name in registry.names()] + [delegate])
    main = run_agent(llm, main_registry, user_message, system=render_prompt("orchestrator_system"), max_turns=max_turns)
    return OrchestratorResult(main.text, main.stop_reason, main, runs)
    # <<< TASK 23
