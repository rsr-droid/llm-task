"""Removing personal details before text reaches the model (Task 23)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Applied in this order. Order matters: a card number contains runs of digits that would otherwise look like
# an account number, and so does a phone number.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){12,18}\d\b")),
    ("PHONE", re.compile(r"(?:\+44\s?7\d{3}|\b07\d{3})\s?\d{3}\s?\d{3}\b")),
    ("SORT_CODE", re.compile(r"\b\d{2}-\d{2}-\d{2}\b")),
    ("ACCOUNT_NUMBER", re.compile(r"\b\d{8}\b")),
]


@dataclass
class Redaction:
    text: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


def redact(text: str) -> Redaction:
    """Replace personal details with [LABEL] and count what was replaced. Internal IDs like ACC-1001 stay."""
    # >>> TASK 23
    counts: dict[str, int] = {}
    for label, pattern in PATTERNS:
        text, n = pattern.subn(f"[{label}]", text)
        if n:
            counts[label] = n
    return Redaction(text, counts)
    # <<< TASK 23
