"""An orchestrator agent that delegates to specialist subagents, on the Messages API (Task 23)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from triage.agent import AgentResult, run_agent  # noqa: F401  (for your code)
from triage.llm import LLMClient
from triage.prompts import render_prompt  # noqa: F401  (for your code)
from triage.tools import Tool, ToolError, ToolRegistry  # noqa: F401  (for your code)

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
    raise NotImplementedError("Task 23: see TASKS.md")


def run_subagent(llm: LLMClient, registry: ToolRegistry, spec: SubagentSpec, task: str) -> AgentResult:
    """Run one subagent on a fresh conversation containing only the task."""
    raise NotImplementedError("Task 23: see TASKS.md")


def build_delegate_tool(
    llm: LLMClient, registry: ToolRegistry, specs: list[SubagentSpec], runs: list[SubagentRun]
) -> Tool:
    """The tool the main agent calls to hand a task to a subagent. Each run is appended to runs."""
    raise NotImplementedError("Task 23: see TASKS.md")


def run_orchestrator(
    llm: LLMClient,
    registry: ToolRegistry,
    user_message: str,
    specs: list[SubagentSpec] | None = None,
    max_turns: int = 8,
) -> OrchestratorResult:
    """Run the main agent with every registry tool plus delegate."""
    raise NotImplementedError("Task 23: see TASKS.md")
