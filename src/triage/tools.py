"""Tools the support agent can call, and a registry that describes them to the model."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from triage.bank import BankData, EscalationLog, UnknownAccountError


class ToolError(Exception):
    """A tool call that can't be completed. The message is sent back to the model as an error result."""


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    func: Callable[..., Any]

    def definition(self) -> dict[str, Any]:
        """The tool definition in the shape the Messages API expects."""
        return {"name": self.name, "description": self.description, "input_schema": self.input_schema}


class ToolRegistry:
    def __init__(self, tools: list[Tool]) -> None:
        self._tools = {tool.name: tool for tool in tools}

    def register(self, tool: Tool) -> None:
        """Add a tool, replacing any tool with the same name."""
        self._tools[tool.name] = tool

    def definitions(self) -> list[dict[str, Any]]:
        return [tool.definition() for tool in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError:
            raise ToolError(f"Unknown tool: {name}") from None


ACCOUNT_ID = {"type": "string", "description": "The customer's account ID, for example ACC-1001"}


def build_registry(bank: BankData, escalations: EscalationLog) -> ToolRegistry:
    def lookup_account(account_id: str) -> dict[str, Any]:
        try:
            account = bank.account(account_id)
        except UnknownAccountError:
            raise ToolError(f"No account with ID {account_id}") from None
        return {
            "account_id": account_id,
            "name": account["name"],
            "plan": account["plan"],
            "balance_gbp": account["balance_gbp"],
            "vulnerable": account["vulnerable"],
        }

    def get_recent_transactions(account_id: str, limit: int = 5) -> dict[str, Any]:
        if account_id not in bank.accounts:
            raise ToolError(f"No account with ID {account_id}")
        if not 1 <= limit <= 20:
            raise ToolError("limit must be between 1 and 20")
        return {"account_id": account_id, "transactions": bank.transactions.get(account_id, [])[-limit:]}

    def escalate_to_human(account_id: str, reason: str, priority: str) -> dict[str, Any]:
        if priority not in ("low", "medium", "high"):
            raise ToolError("priority must be low, medium or high")
        if not reason.strip():
            raise ToolError("reason must not be empty")
        escalations.add(account_id, reason, priority)
        return {"escalated": True, "account_id": account_id, "priority": priority}

    # >>> TASK 6 [delete]
    def get_card_status(account_id: str) -> dict[str, Any]:
        try:
            account = bank.account(account_id)
        except UnknownAccountError:
            raise ToolError(f"No account with ID {account_id}") from None
        return {"account_id": account_id, "card_last4": account["card_last4"], "card_status": account["card_status"]}

    # <<< TASK 6

    tools = [
        Tool(
            name="lookup_account",
            description="Look up a customer's account: name, plan, balance and whether they are flagged as vulnerable.",
            input_schema={"type": "object", "properties": {"account_id": ACCOUNT_ID}, "required": ["account_id"]},
            func=lookup_account,
        ),
        Tool(
            name="get_recent_transactions",
            description=(
                "Get a customer's most recent transactions, newest last. Use it to check payments they ask about."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "account_id": ACCOUNT_ID,
                    "limit": {"type": "integer", "description": "How many transactions, 1 to 20", "default": 5},
                },
                "required": ["account_id"],
            },
            func=get_recent_transactions,
        ),
        Tool(
            name="escalate_to_human",
            description=(
                "Hand the case to a human colleague. Use it when money may be at risk, the customer sounds "
                "vulnerable, or you can't resolve the request. Give a specific reason."
            ),
            input_schema={
                "type": "object",
                "properties": {
                    "account_id": ACCOUNT_ID,
                    "reason": {"type": "string", "description": "Why a person needs to handle this"},
                    "priority": {"type": "string", "enum": ["low", "medium", "high"]},
                },
                "required": ["account_id", "reason", "priority"],
            },
            func=escalate_to_human,
        ),
        # >>> TASK 6 [delete]
        Tool(
            name="get_card_status",
            description=(
                "Get the status of a customer's card (active, frozen or lost_reported) and its last four digits. "
                "Use it for questions about frozen, lost or replacement cards."
            ),
            input_schema={"type": "object", "properties": {"account_id": ACCOUNT_ID}, "required": ["account_id"]},
            func=get_card_status,
        ),
        # <<< TASK 6
    ]
    return ToolRegistry(tools)
