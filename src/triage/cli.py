"""Triage customer messages from a folder or a CSV export and store the results (Task 18 adds the options).

Usage:
    python -m triage.cli data/messages [--db triage.db] [--limit N] [--dry-run]
    python -m triage.cli --inbox data/inbox.csv [--db triage.db] [--limit N] [--dry-run]
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from triage.classify import triage_and_store
from triage.config import Settings
from triage.ingest import load_inbox, to_message_text
from triage.llm import LLMClient
from triage.repository import TriageRepository

logger = logging.getLogger(__name__)


def load_folder(folder: Path) -> list[tuple[str, str]]:
    """(message_id, text) for every .txt file in the folder, sorted by file name."""
    return [(path.stem, path.read_text()) for path in sorted(folder.glob("*.txt"))]


def load_inbox_messages(path: Path) -> list[tuple[str, str]]:
    """(message_id, text) for every clean row of a CSV export; log each rejected row."""
    # >>> TASK 18
    result = load_inbox(path)
    for rejected in result.rejected:
        logger.warning(f"Rejected {rejected.message_id or f'row {rejected.row_number}'}: {rejected.reason}")
    return [(message.message_id, to_message_text(message)) for message in result.messages]
    # <<< TASK 18


def run(folder: Path, repo: TriageRepository, llm: LLMClient) -> int:
    return run_messages(load_folder(folder), repo, llm)


def run_messages(
    messages: list[tuple[str, str]],
    repo: TriageRepository | None,
    llm: LLMClient | None,
    *,
    dry_run: bool = False,
    limit: int | None = None,
) -> int:
    """Triage and store each message, or with dry_run only log what would happen. Returns how many were handled."""
    # >>> TASK 18
    selected = messages[:limit] if limit is not None else messages
    for message_id, text in selected:
        if dry_run:
            logger.info(f"Would triage {message_id}")
            continue
        result = triage_and_store(llm, repo, message_id, text)
        logger.info(f"{message_id}: {result.status} {result.category or ''}".rstrip())
    if dry_run:
        logger.info(f"Dry run: {len(selected)} messages would be triaged")
    return len(selected)
    # <<< TASK 18


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Triage customer messages")
    parser.add_argument("folder", type=Path, nargs="?", help="Folder of .txt messages")
    parser.add_argument("--db", default=None, help="SQLite file for the results")
    # >>> TASK 18
    parser.add_argument("--inbox", type=Path, default=None, help="CSV export of messages instead of a folder")
    parser.add_argument("--limit", type=int, default=None, help="Only handle the first N messages")
    parser.add_argument("--dry-run", action="store_true", help="Log what would be triaged; no API calls or writes")
    args = parser.parse_args(argv)
    if (args.folder is None) == (args.inbox is None):
        parser.error("give either a folder or --inbox")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    messages = load_folder(args.folder) if args.folder else load_inbox_messages(args.inbox)
    if args.dry_run:
        run_messages(messages, None, None, dry_run=True, limit=args.limit)
        return 0
    settings = Settings.from_env()
    repo = TriageRepository(args.db or settings.db_path)
    count = run_messages(messages, repo, LLMClient(settings=settings), limit=args.limit)
    # <<< TASK 18
    logger.info(f"Triaged {count} messages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
