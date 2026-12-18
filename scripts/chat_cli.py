"""Talk to the support agent from the terminal, one SdkChat session for the whole conversation.

Run from the repo root, inside the venv, with ANTHROPIC_API_KEY set:

    python scripts/chat_cli.py

Type "quit" or "exit" (or press Ctrl+C) to end the conversation.
"""

from __future__ import annotations

import asyncio

from triage.bank import BankData, EscalationLog
from triage.chat import SdkChat
from triage.config import Settings
from triage.tools import build_registry


async def main() -> None:
    registry = build_registry(BankData.load(), EscalationLog())
    settings = Settings.from_env()

    async with SdkChat(registry, settings) as chat:
        while True:
            text = await asyncio.to_thread(input, "you> ")
            if text.strip() in ("quit", "exit"):
                break
            if not text.strip():
                continue  # send() raises ValueError on a blank message
            reply = await chat.send(text)
            print("agent>", reply.text)
            print("  tools:", reply.tool_calls)


if __name__ == "__main__":
    asyncio.run(main())
