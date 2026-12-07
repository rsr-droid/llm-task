"""Read-only access to the bank's account and transaction data, plus an escalation log."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from triage.config import DATA_DIR


class UnknownAccountError(KeyError):
    pass


@dataclass
class BankData:
    accounts: dict[str, dict[str, Any]]
    transactions: dict[str, list[dict[str, Any]]]

    @classmethod
    def load(cls, data_dir: Path = DATA_DIR) -> "BankData":
        accounts = json.loads((data_dir / "accounts.json").read_text())
        transactions = json.loads((data_dir / "transactions.json").read_text())
        return cls(accounts=accounts, transactions=transactions)

    def account(self, account_id: str) -> dict[str, Any]:
        try:
            return self.accounts[account_id]
        except KeyError:
            raise UnknownAccountError(account_id) from None


@dataclass
class Escalation:
    account_id: str
    reason: str
    priority: str


@dataclass
class EscalationLog:
    items: list[Escalation] = field(default_factory=list)

    def add(self, account_id: str, reason: str, priority: str) -> Escalation:
        escalation = Escalation(account_id=account_id, reason=reason, priority=priority)
        self.items.append(escalation)
        return escalation

    def for_account(self, account_id: str) -> list[Escalation]:
        return [e for e in self.items if e.account_id == account_id]
