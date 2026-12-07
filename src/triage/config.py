"""Settings read from the environment (and a .env file, if present)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT_DIR / "data"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


@dataclass(frozen=True)
class Settings:
    model: str = "claude-haiku-5-5"
    judge_model: str = "claude-haiku-5-5"
    max_tokens: int = 1024
    db_path: str = "triage.db"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            model=os.getenv("TRIAGE_MODEL", cls.model),
            judge_model=os.getenv("JUDGE_MODEL", cls.judge_model),
            max_tokens=int(os.getenv("TRIAGE_MAX_TOKENS", cls.max_tokens)),
            db_path=os.getenv("TRIAGE_DB", cls.db_path),
        )
