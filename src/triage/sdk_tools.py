"""Serving the bank's tools to the agent from an in-process MCP server (Task 2)."""

from __future__ import annotations

import json
from typing import Any

from claude_agent_sdk import SdkMcpTool, tool

from triage.tools import Tool, ToolRegistry

SERVER_NAME = "bank"


def sdk_tool_name(name: str) -> str:
    """The name Claude sees for one of our tools: mcp__<server>__<tool>."""
    # >>> TASK 2
    return f"mcp__{SERVER_NAME}__{name}"
    # <<< TASK 2


def build_sdk_tools(registry: ToolRegistry) -> list[SdkMcpTool[Any]]:
    """One Agent SDK tool per registry tool, in registry order."""
    # >>> TASK 2
    return [_wrap(registry.get(name)) for name in registry.names()]
    # <<< TASK 2


def _wrap(source: Tool) -> SdkMcpTool[Any]:
    """Wrap one registry tool: its result as JSON text, or its error message with is_error."""

    # >>> TASK 2
    @tool(source.name, source.description, source.input_schema)
    async def handler(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = source.func(**args)
        except Exception as error:
            return {"content": [{"type": "text", "text": str(error)}], "is_error": True}
        return {"content": [{"type": "text", "text": json.dumps(result)}]}

    return handler
    # <<< TASK 2
