"""An agent that answers policy questions with a search tool, and code that checks its citations (Task 18)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any  # noqa: F401  (for your code)

from claude_agent_sdk import ClaudeAgentOptions, create_sdk_mcp_server  # noqa: F401  (for your code)

from triage.agent import run_agent  # noqa: F401  (for your code)
from triage.config import Settings
from triage.prompts import render_prompt  # noqa: F401  (for your code)
from triage.sdk_tools import SERVER_NAME, build_sdk_tools, sdk_tool_name  # noqa: F401  (for your code)
from triage.search import Index
from triage.tools import Tool, ToolError, ToolRegistry  # noqa: F401  (for your code)

logger = logging.getLogger(__name__)

NOT_FOUND = "I couldn't find that in our policies."
CITATION = re.compile(r"\[([a-z0-9-]+#\d+)\]")
SEARCH_TOOL = "search_policies"


@dataclass
class PolicyAnswer:
    text: str
    citations: list[str] = field(default_factory=list)
    retrieved: list[str] = field(default_factory=list)


def build_policy_tool(index: Index, retrieved: list[str]) -> Tool:
    """A search_policies tool. Every chunk ID it returns is appended to retrieved, once, in order."""
    def search_policies(query: str, k: int = 3) -> dict[str, Any]:
        if not query.strip():
            raise ToolError("wuery  ust not be empty")
        if not 1 <= k <= 5:
            raise ToolError("k must be between 1 and 5")
        hits = index.search(query, k=k)
        for hit in hits:
            if hit.chunk.id not in retrieved:
                retrieved.append(hit.chunk.id)
        return {
            "results": [
                {"id": h.chunk.id, "policy": h.chunk.policy, "text": h.chunk.text, "score": round(h.score, 3)}
            for h in hits
            ]
        }
    return Tool(
        name=SEARCH_TOOL,
        description=(
            "Search Northgate Bank's policies (cards, fraud refunds, fees, limits, app access). Returns extracts "
            "with IDs; cite the ID in square brackets when you use one, for example [card-freezing#1]."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look up, in plain words"},
                "k": {"type": "integer", "description": "How many extracts, 1 to 5", "default": 3},
            },
            "required": ["query"],
        },
        func=search_policies,
    )

def policy_options(index: Index, settings: Settings, retrieved: list[str]) -> ClaudeAgentOptions:
    """Only the search tool, nothing waiting for a human, no settings files, and the policy_qa_system prompt."""
    # >>> TASK 18
    registry = ToolRegistry([build_policy_tool(index, retrieved)])
    return ClaudeAgentOptions(
        mcp_servers={SERVER_NAME: create_sdk_mcp_server(name=SERVER_NAME, tools=build_sdk_tools(registry))},
        tools=[],
        allowed_tools=[sdk_tool_name(SEARCH_TOOL)],
        permission_mode="dontAsk",
        setting_sources=[],
        max_turns=4,
        system_prompt=render_prompt("policy_qa_system"),
        model=settings.model,
    )


async def answer_policy_question(
    question: str, index: Index, settings: Settings, retrieved: list[str] | None = None
) -> PolicyAnswer:
    """Answer with the agent, keeping only citations to chunks the search tool really returned."""
    # >>> TASK 18
    seen = retrieved if retrieved is not None else []
    summary = await run_agent(question, policy_options(index, settings, seen))
    text = summary.text.strip()
    if text == NOT_FOUND:
        return PolicyAnswer(NOT_FOUND, [], seen)
    citations: list[str] = []
    for chunk_id in CITATION.findall(text):
        if chunk_id in seen and chunk_id not in citations:
            citations.append(chunk_id)
    if not citations:
        logger.warning("Uncited answer replaced with not-found")
        return PolicyAnswer(NOT_FOUND, [], seen)
    return PolicyAnswer(text, citations, seen)
    # <<< TASK 18
