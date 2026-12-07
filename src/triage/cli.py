"""Triage every message in a folder and store the results.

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


def run(folder: Path, repo: TriageRepository, llm: LLMClient) -> int:
    count = 0
    for path in sorted(folder.glob("*.txt")):
        result = triage_and_store(llm, repo, path.stem, path.read_text())
        logger.info(f"{path.stem}: {result.status} {result.category or ''}".rstrip())
        count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser(description="Triage a folder of customer messages")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--db", default=None, help="SQLite file for the results")
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    repo = TriageRepository(args.db or settings.db_path)
    count = run(args.folder, repo, LLMClient(settings=settings))
    logger.info(f"Triaged {count} messages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
