"""The one place the service talks to the Agent SDK.

Every task calls `await runner.run(prompt, options)` instead of calling `query()` directly. Unit tests replace
`triage.runner.run` with a fake that plays back ready-made messages and records the options you sent, so they
need no API key. Import the module (`from triage import runner`) and call `runner.run(...)`, so the fake is used.
"""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import ClaudeAgentOptions, query


async def run(prompt: str, options: ClaudeAgentOptions) -> list[Any]:
    """Run one query() and return every message it produced, in order."""
    return [message async for message in query(prompt=prompt, options=options)]
