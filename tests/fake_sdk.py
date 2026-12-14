"""A stand-in for triage.runner.run, and helpers that build the messages the Agent SDK yields."""

from __future__ import annotations

from typing import Any, Callable

from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock

Reply = list[Any] | Callable[[str, Any], list[Any]]


class FakeRun:
    """Plays back one queued reply per call to run(prompt, options), and records every call.

    Queue replies with fake_run.add(...): each is a list of messages, or a function (prompt, options) -> messages
    for replies that need to do something, such as call a tool. Afterwards, fake_run.calls holds (prompt, options)
    for every call, in order.
    """

    def __init__(self) -> None:
        self.replies: list[Reply] = []
        self.calls: list[tuple[str, Any]] = []

    def add(self, *replies: Reply) -> None:
        self.replies.extend(replies)

    async def __call__(self, prompt: str, options: Any) -> list[Any]:
        self.calls.append((prompt, options))
        if not self.replies:
            raise AssertionError(f"runner.run was called more times than replies were queued (prompt: {prompt!r})")
        reply = self.replies.pop(0)
        return list(reply(prompt, options) if callable(reply) else reply)


def text(text: str, parent: str | None = None) -> AssistantMessage:
    """An assistant message with one text block. parent marks a message from inside a subagent."""
    return AssistantMessage(content=[TextBlock(text=text)], model="claude-fake", parent_tool_use_id=parent)


def tool_call(name: str, parent: str | None = None, tool_id: str | None = None, **args: Any) -> AssistantMessage:
    """An assistant message asking for one tool. Its block id is tool_id, or "id-<name>"."""
    block = ToolUseBlock(id=tool_id or f"id-{name}", name=name, input=args)
    return AssistantMessage(content=[block], model="claude-fake", parent_tool_use_id=parent)


def result(
    text: str | None = "",
    *,
    is_error: bool = False,
    num_turns: int = 1,
    cost: float | None = 0.001,
    subtype: str = "success",
    structured_output: Any = None,
) -> ResultMessage:
    """The ResultMessage that ends every run."""
    return ResultMessage(
        subtype=subtype,
        duration_ms=1,
        duration_api_ms=1,
        is_error=is_error,
        num_turns=num_turns,
        session_id="session-1",
        total_cost_usd=cost,
        result=text,
        structured_output=structured_output,
    )
