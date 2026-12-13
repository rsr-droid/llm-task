"""The same support agent on the Claude Agent SDK (Tasks 10 and 11)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import json

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    SdkMcpTool,
    tool,
    create_sdk_mcp_server,
    query,
    ResultMessage,
    ToolUseBlock,
    TextBlock,
    HookMatcher
)

from triage.config import Settings
from triage.prompts import render_prompt
from triage.tools import Tool, ToolRegistry

SERVER_NAME = "bank"   # our in-process MCP server; Claude sees tools as mcp__bank__<name>
MAX_TURNS = 8          # Task 10 Req 3: hard cap on agent turns
MAX_BUDGET_USD = 0.50  # Task 10 Req 3: hard cap on spend per run


@dataclass
class SdkRunResult:
    """What run_sdk_agent returns (Task 10 Req 5). The SDK's version of Task 5's AgentResult."""
    text: str
    num_turns: int
    total_cost_usd: float | None
    is_error: bool
    tool_calls: list[str] = field(default_factory=list)


# ======================================================================================
# TASK 10: wrap our tools for the SDK, configure it, run it, summarise the run
# ======================================================================================


def sdk_tool_name(name: str) -> str:
    """The name Claude sees for one of our tools once it's served from the in-process MCP server."""
    # Task 10 Req 1: just builds a string. It does NOT run anything.
    # sdk_tool_name("escalate_to_human") -> "mcp__bank__escalate_to_human"
    # Use it wherever WE refer to a tool in the SDK config (allowed_tools, hook matchers).
    return f"mcp__{SERVER_NAME}__{name}"


def build_sdk_tools(registry: ToolRegistry) -> list[SdkMcpTool[Any]]:
    """Wrap every tool in the registry as an Agent SDK tool."""
    # Task 10 Req 2: wrap EVERY registry tool. Nothing runs here; we only get a list of ready-to-call tools.
    return [_wrap(registry.get(name)) for name in registry.names()]


def _wrap(source: Tool) -> SdkMcpTool[Any]:
    # Task 10 Req 2: @tool gives the SDK the same name, description and input schema as our registry tool,
    # so Claude knows what the tool does and what arguments to fill in.
    @tool(source.name, source.description, source.input_schema)
    async def handler(args):
        # This body runs LATER, inside query(), only when Claude asks for this tool.
        # `args` is the dict Claude filled in, e.g. {"account_id": "ACC-1001"}.
        try:
            result = source.func(**args)
        except Exception as error:
            # Task 10 Req 2: any failure goes back to Claude as text flagged is_error (same idea as Task 5),
            # so the agent can recover instead of the whole run crashing.
            return {"content": [{"type": "text", "text": str(error)}], "is_error": True}
        # Task 10 Req 2: success -> the result as JSON text, in MCP's {"content": [...]} format.
        return {"content": [{"type": "text", "text": json.dumps(result)}]}

    # Hand back the wrapped function WITHOUT calling it.
    return handler


def build_options(
    registry: ToolRegistry, settings: Settings, audit_log: list[dict[str, Any]] | None = None
) -> ClaudeAgentOptions:
    """Options for a headless run: only our tools, no built-in tools, no settings files, capped turns and spend."""
    # Task 10 Req 3: put all wrapped tools in one in-process MCP server called "bank".
    server = create_sdk_mcp_server(SERVER_NAME, tools=build_sdk_tools(registry))
    options = ClaudeAgentOptions(
        system_prompt=render_prompt("agent_system"),  # same system prompt as Task 5 (Task 2 template)
        model=settings.model,
        mcp_servers={SERVER_NAME: server},            # give the agent our bank tools
        tools=[],                                     # NO built-in Claude Code tools (Bash, Read, Edit...)
        allowed_tools=[sdk_tool_name(name) for name in registry.names()],  # pre-approve every bank tool
        permission_mode="dontAsk",                    # headless: never wait for a human to click "allow"
        setting_sources=[],                           # don't load settings files (e.g. this repo's CLAUDE.md)
        max_turns=MAX_TURNS,                          # stop a runaway loop
        max_budget_usd=MAX_BUDGET_USD,                # stop a runaway bill
        hooks=build_hooks(audit_log if audit_log is not None else []),  # Task 11 rules
    )
    return options


# Task 10 Req 4: run the agent. query() does the whole loop that we wrote by hand in Task 5:
# call Claude, run any tools it asks for (via the handlers above), send results back, repeat.
# It streams messages as it goes; we collect them all, then summarise.
async def run_sdk_agent(
    prompt: str, registry: ToolRegistry, settings: Settings, audit_log: list[dict[str, Any]] | None = None
) -> SdkRunResult:
    """Run the agent with query() and summarise what happened."""
    # `prompt` is the customer's message, like Task 5's user_message.
    messages = [message async for message in query(prompt=prompt, options=build_options(registry, settings, audit_log))]
    return summarise_run(messages)


def summarise_run(messages: list[Any]) -> SdkRunResult:
    """Turn the messages from query() into an SdkRunResult."""
    # The stream looks like: SystemMessage, AssistantMessage, UserMessage (tool results), ..., ResultMessage.
    tool_calls: list[str] = []
    last_text = ""
    for message in messages:
        if isinstance(message, AssistantMessage):
            # Remember the latest assistant text, as a fallback if ResultMessage.result is None (Req 5).
            texts = [block.text for block in message.content if isinstance(block, TextBlock)]
            if texts:
                last_text = "".join(texts)
            # Req 5: tool_calls = the NAME of every ToolUseBlock, in order.
            tool_calls += [block.name for block in message.content if isinstance(block, ToolUseBlock)]

    # ResultMessage comes once, at the end, and summarises the WHOLE run (turns, cost, error flag, final text).
    results = [message for message in messages if isinstance(message, ResultMessage)]
    if not results:
        # Req 5: no ResultMessage means the run never finished properly, so it's an error.
        return SdkRunResult(text=last_text, num_turns=0, total_cost_usd=None, is_error=True, tool_calls=tool_calls)
    final = results[-1]  # normally exactly one; [-1] = the last, to be safe
    return SdkRunResult(
        text=final.result if final.result is not None else last_text,  # Req 5: result, else last assistant text
        num_turns=final.num_turns,
        total_cost_usd=final.total_cost_usd,
        is_error=final.is_error,
        tool_calls=tool_calls,
    )


# ======================================================================================
# TASK 11: hooks = our own code that runs before / after the SDK runs a tool
# ======================================================================================


def build_hooks(audit_log: list[dict[str, Any]]) -> dict[str, list[HookMatcher]]:
    """Hooks for build_options: block escalations without a proper reason, and audit every tool call."""
    hooks: dict[str, list[HookMatcher]] = {}
    # Task 11 Req 3:
    #   PreToolUse  = runs BEFORE a tool; it can block the call.
    #   PostToolUse = runs AFTER a tool has run.
    #   matcher=... = only for tools with this name. Must be the full mcp__bank__ name, or it never matches.
    #   no matcher  = every tool.
    hooks = {
        "PreToolUse": [HookMatcher(matcher=sdk_tool_name("escalate_to_human"), hooks=[require_escalation_reason])],
        "PostToolUse": [HookMatcher(hooks=[make_audit_hook(audit_log)])],
    }
    return hooks


async def require_escalation_reason(
    input_data: dict[str, Any], tool_use_id: str | None, context: Any
) -> dict[str, Any]:
    """PreToolUse hook: block an escalation whose reason is shorter than 10 characters."""
    # Task 11 Req 1. input_data["tool_input"] holds the arguments Claude wants to pass,
    # e.g. {"account_id": "ACC-1001", "reason": "fraud", "priority": "high"}.
    reason = str(input_data.get("tool_input", {}).get("reason", "")).strip()
    if len(reason) < 10:
        # Deny the call. The tool never runs; Claude gets this reason back and can retry with a better one.
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "Escalations need a specific reason of at least 10 characters.",
            }
        }
    # Empty dict = "no objection", so the tool runs as normal.
    return {}


def make_audit_hook(audit_log: list[dict[str, Any]]):
    """PostToolUse hook factory: record every tool call in audit_log."""

    # Task 11 Req 2. A "factory": it builds and returns the hook function.
    # The inner `audit` function remembers `audit_log`, so each run can write to its own list.
    async def audit(input_data: dict[str, Any], tool_use_id: str | None, context: Any) -> dict[str, Any]:
        audit_log.append({"tool": input_data.get("tool_name"), "input": input_data.get("tool_input")})
        return {}  # nothing to change, just record

    return audit
