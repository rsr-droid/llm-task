"""A fake Anthropic API server for unit tests.

It plugs into the real `anthropic.Anthropic` client through an HTTP mock transport, so your code uses the real
SDK (real request building, real response types, real errors, real `messages.parse`). Responses are queued in
order. Every request is recorded, and requests that break the Messages API's tool-use rules are rejected with
the same 400 error the real API returns, so protocol mistakes fail here as they would in production.
"""

from __future__ import annotations

import asyncio
import itertools
import json
from typing import Any

import anthropic
import httpx2

_ids = itertools.count(1)


def text_response(text: str, stop_reason: str = "end_turn", input_tokens: int = 25, output_tokens: int = 15) -> dict:
    return _message([{"type": "text", "text": text}], stop_reason, input_tokens, output_tokens)


def json_response(payload: Any, stop_reason: str = "end_turn") -> dict:
    """A response whose text is JSON, as structured output returns it (pass a str to send invalid JSON)."""
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return text_response(text, stop_reason)


def tool_use_response(*calls: tuple[str, dict], text: str | None = None) -> dict:
    """A response asking for one or more tools, e.g. tool_use_response(("lookup_account", {"account_id": "ACC-1"}))."""
    content: list[dict] = [{"type": "text", "text": text}] if text else []
    for name, tool_input in calls:
        content.append({"type": "tool_use", "id": f"toolu_{next(_ids):04d}", "name": name, "input": tool_input})
    return _message(content, "tool_use", 40, 30)


def error_response(status: int, error_type: str, message: str = "error", headers: dict | None = None) -> tuple:
    """An API error, e.g. error_response(429, "rate_limit_error") or error_response(529, "overloaded_error")."""
    return ("error", status, {"type": "error", "error": {"type": error_type, "message": message}}, headers or {})


def _message(content: list[dict], stop_reason: str, input_tokens: int, output_tokens: int) -> dict:
    return {
        "id": f"msg_{next(_ids):04d}",
        "type": "message",
        "role": "assistant",
        "model": "claude-fake",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
    }


class FakeAnthropic:
    def __init__(self) -> None:
        self._queue: list[Any] = []
        self.requests: list[dict] = []
        self.in_flight = 0
        self.max_in_flight = 0

    def queue(self, *responses: Any) -> "FakeAnthropic":
        """Queue responses in order. Each is a response dict, an error_response(...), or a function that takes the
        request body and returns either (useful when concurrent requests arrive in any order)."""
        self._queue.extend(responses)
        return self

    @property
    def remaining(self) -> int:
        return len(self._queue)

    def client(self) -> anthropic.Anthropic:
        transport = httpx2.MockTransport(self._handle)
        return anthropic.Anthropic(api_key="test-key", http_client=httpx2.Client(transport=transport), max_retries=0)

    def async_client(self, delay: float = 0.0) -> anthropic.AsyncAnthropic:
        """An AsyncAnthropic client on the same fake. `delay` (seconds) keeps requests in flight so tests can
        check concurrency limits through `max_in_flight`."""

        async def handle(request: httpx2.Request) -> httpx2.Response:
            self.in_flight += 1
            self.max_in_flight = max(self.max_in_flight, self.in_flight)
            try:
                await asyncio.sleep(delay)
                return self._handle(request)
            finally:
                self.in_flight -= 1

        transport = httpx2.MockTransport(handle)
        return anthropic.AsyncAnthropic(
            api_key="test-key", http_client=httpx2.AsyncClient(transport=transport), max_retries=0
        )

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        self.requests.append(body)
        problem = protocol_problem(body)
        if problem:
            return httpx2.Response(
                400, json={"type": "error", "error": {"type": "invalid_request_error", "message": problem}}
            )
        if not self._queue:
            message = (
                f"[fake server] Unexpected API call #{len(self.requests)}: no responses left in the fake. "
                "Is your code calling the API more often than it should (for example, looping)?"
            )
            return httpx2.Response(
                400, json={"type": "error", "error": {"type": "invalid_request_error", "message": message}}
            )
        response = self._queue.pop(0)
        if callable(response):  # a responder: builds the response from the request body
            response = response(body)
        if isinstance(response, tuple) and response[0] == "error":
            _, status, payload, headers = response
            return httpx2.Response(status, json=payload, headers=headers)
        return httpx2.Response(200, json=response)


def protocol_problem(body: dict) -> str | None:
    """The first rule this request breaks, worded like the real API's error, or None."""
    for key in ("model", "max_tokens", "messages"):
        if key not in body:
            return f"{key}: Field required"
    messages = body["messages"]
    if not messages or messages[0]["role"] != "user":
        return "messages: first message must use the user role"
    for i, message in enumerate(messages):
        if message["role"] != "assistant" or isinstance(message["content"], str):
            continue
        tool_ids = [block["id"] for block in message["content"] if block.get("type") == "tool_use"]
        if not tool_ids:
            continue
        following = messages[i + 1] if i + 1 < len(messages) else None
        if following is None or following["role"] != "user" or isinstance(following["content"], str):
            return (
                f"messages.{i + 1}: `tool_use` ids were found without `tool_result` blocks immediately after: "
                f"{', '.join(tool_ids)}. Each `tool_use` block must have a corresponding `tool_result` block "
                "in the next message."
            )
        blocks = following["content"]
        result_ids = [block.get("tool_use_id") for block in blocks if block.get("type") == "tool_result"]
        missing = [tool_id for tool_id in tool_ids if tool_id not in result_ids]
        if missing:
            return (
                f"messages.{i + 1}: `tool_use` ids were found without `tool_result` blocks immediately after: "
                f"{', '.join(missing)}. Each `tool_use` block must have a corresponding `tool_result` block "
                "in the next message."
            )
        first_text = next((j for j, block in enumerate(blocks) if block.get("type") != "tool_result"), len(blocks))
        if any(block.get("type") == "tool_result" for block in blocks[first_text:]):
            return f"messages.{i + 1}: `tool_result` blocks must come first in the content array, before any text."
    for i, message in enumerate(messages):
        if message["role"] == "user" and not isinstance(message["content"], str):
            for block in message["content"]:
                if block.get("type") == "tool_result":
                    previous = messages[i - 1] if i > 0 else None
                    previous_ids = (
                        [b.get("id") for b in previous["content"] if b.get("type") == "tool_use"]
                        if previous and previous["role"] == "assistant" and not isinstance(previous["content"], str)
                        else []
                    )
                    if block.get("tool_use_id") not in previous_ids:
                        return (
                            f"messages.{i}: unexpected `tool_use_id` found in `tool_result` blocks: "
                            f"{block.get('tool_use_id')}. Each `tool_result` block must have a corresponding "
                            "`tool_use` block in the previous message."
                        )
    return None
