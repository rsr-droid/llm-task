"""Serving the bank's tools to the agent from an in-process MCP server (Task 2)."""

from __future__ import annotations

import json  # noqa: F401  (for your code)
from typing import Any

from claude_agent_sdk import SdkMcpTool, tool  # noqa: F401  (for your code)

from triage.tools import Tool, ToolRegistry

SERVER_NAME = "bank"


def sdk_tool_name(name: str) -> str:
    """The name Claude sees for one of our tools: mcp__<server>__<tool>."""
    raise NotImplementedError("Task 2: see TASKS.md")


def build_sdk_tools(registry: ToolRegistry) -> list[SdkMcpTool[Any]]:
    """One Agent SDK tool per registry tool, in registry order."""
    raise NotImplementedError("Task 2: see TASKS.md")


def _wrap(source: Tool) -> SdkMcpTool[Any]:
    """Wrap one registry tool: its result as JSON text, or its error message with is_error."""

    raise NotImplementedError("Task 2: see TASKS.md")
