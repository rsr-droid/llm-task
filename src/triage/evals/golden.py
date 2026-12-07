"""Loading the golden set and the human labels."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from triage.config import DATA_DIR

GOLDEN_SET = DATA_DIR / "golden_set.jsonl"
HUMAN_LABELS = DATA_DIR / "human_labels.jsonl"


@dataclass(frozen=True)
class GoldenCase:
    id: str
    message: str
    expected_category: str
    expected_urgency: str
    expected_escalation: bool


@dataclass(frozen=True)
class HumanLabel:
    id: str
    message: str
    reply: str
    human_pass: bool


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def load_cases(path: Path = GOLDEN_SET) -> list[GoldenCase]:
    return [GoldenCase(**row) for row in _read_jsonl(path)]


def load_labels(path: Path = HUMAN_LABELS) -> list[HumanLabel]:
    return [HumanLabel(**row) for row in _read_jsonl(path)]
