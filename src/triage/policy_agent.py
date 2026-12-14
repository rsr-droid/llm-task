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

    raise NotImplementedError("Task 18: see TASKS.md")


def policy_options(index: Index, settings: Settings, retrieved: list[str]) -> ClaudeAgentOptions:
    """Only the search tool, nothing waiting for a human, no settings files, and the policy_qa_system prompt."""
    raise NotImplementedError("Task 18: see TASKS.md")


async def answer_policy_question(
    question: str, index: Index, settings: Settings, retrieved: list[str] | None = None
) -> PolicyAnswer:
    """Answer with the agent, keeping only citations to chunks the search tool really returned."""
    raise NotImplementedError("Task 18: see TASKS.md")
