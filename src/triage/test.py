import asyncio
from claude_agent_sdk import (
    query, tool, create_sdk_mcp_server, ClaudeAgentOptions,
    AssistantMessage, UserMessage, ResultMessage, SystemMessage,
    TextBlock, ToolUseBlock, ToolResultBlock,
)

from dotenv import load_dotenv
load_dotenv()


@tool("add", "Add two numbers", {"a": float, "b": float})
async def add(args):
    return {"content": [{"type": "text", "text": str(args["a"] + args["b"])}]}

server = create_sdk_mcp_server(name="calc", tools=[add])

options = ClaudeAgentOptions(
    mcp_servers={"calc": server},
    tools=[],                         # no built-in tools
    allowed_tools=["mcp__calc__add"], # pre-approve ours
    max_turns=5,
)

async def main():
    async for msg in query(prompt="What is 2.5 + 4, then add 10?", options=options):
        if isinstance(msg, SystemMessage):
            print("INIT", msg.data.get("tools"))
        elif isinstance(msg, AssistantMessage):
            for b in msg.content:
                if isinstance(b, ToolUseBlock):
                    print("CALL", b.name, b.input)
                elif isinstance(b, TextBlock):
                    print("SAY ", b.text)
        elif isinstance(msg, UserMessage):
            for b in msg.content if isinstance(msg.content, list) else []:
                if isinstance(b, ToolResultBlock):
                    print("RESULT", b.content, "error" if b.is_error else "")
        elif isinstance(msg, ResultMessage):
            print("DONE", msg.result, "| turns:", msg.num_turns, "| error:", msg.is_error)

asyncio.run(main())