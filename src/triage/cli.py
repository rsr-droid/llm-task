"""Triage every message in a folder and store the results (Task 18 adds options and CSV input).

Usage: python -m triage.cli data/messages [--db triage.db]
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from triage.classify import triage_and_store
from triage.config import Settings
from triage.llm import LLMClient
from triage.repository import TriageRepository

logger = logging.getLogger(__name__)


def load_folder(folder: Path) -> list[tuple[str, str]]:
    """(message_id, text) for every .txt file in the folder, sorted by file name."""
    return [(path.stem, path.read_text()) for path in sorted(folder.glob("*.txt"))]


def load_inbox_messages(path: Path) -> list[tuple[str, str]]:
    """(message_id, text) for every clean row of a CSV export; log each rejected row."""
    raise NotImplementedError("Task 18: see TASKS.md")


def run(folder: Path, repo: TriageRepository, llm: LLMClient) -> int:
    count = 0
    for message_id, text in load_folder(folder):
        result = triage_and_store(llm, repo, message_id, text)
        logger.info(f"{message_id}: {result.status} {result.category or ''}".rstrip())
        count += 1
    return count


def run_messages(
    messages: list[tuple[str, str]],
    repo: TriageRepository | None,
    llm: LLMClient | None,
    *,
    dry_run: bool = False,
    limit: int | None = None,
) -> int:
    """Triage and store each message, or with dry_run only log what would happen. Returns how many were handled."""
    raise NotImplementedError("Task 18: see TASKS.md")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Triage a folder of customer messages")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--db", default=None, help="SQLite file for the results")
    # TODO(Task 18): see TASKS.md
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    repo = TriageRepository(args.db or settings.db_path)
    count = run(args.folder, repo, LLMClient(settings=settings))
    logger.info(f"Triaged {count} messages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
