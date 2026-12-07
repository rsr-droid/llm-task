"""Task 18: command-line options"""

import logging
from unittest.mock import MagicMock, patch

import pytest

from triage.cli import load_inbox_messages, main, run_messages
from triage.config import DATA_DIR
from triage.models import TriageResult

MESSAGES = [("a", "first"), ("b", "second"), ("c", "third")]


def _fake_triage(llm, repo, message_id, message):
    return TriageResult(message_id=message_id, status="triaged", category="payments")


def test_dry_run_calls_nothing_and_logs(caplog):
    with patch("triage.cli.triage_and_store") as triage_and_store, caplog.at_level(logging.INFO):
        count = run_messages(MESSAGES, None, None, dry_run=True)
    triage_and_store.assert_not_called()
    assert count == 3
    assert caplog.messages == [
        "Would triage a",
        "Would triage b",
        "Would triage c",
        "Dry run: 3 messages would be triaged",
    ]


def test_limit_takes_the_first_n():
    with patch("triage.cli.triage_and_store", side_effect=_fake_triage) as triage_and_store:
        count = run_messages(MESSAGES, MagicMock(), MagicMock(), limit=2)
    assert count == 2
    assert [c.args[2] for c in triage_and_store.call_args_list] == ["a", "b"]


def test_normal_run_logs_each_result(caplog):
    with patch("triage.cli.triage_and_store", side_effect=_fake_triage), caplog.at_level(logging.INFO):
        run_messages(MESSAGES[:1], MagicMock(), MagicMock())
    assert caplog.messages == ["a: triaged payments"]


def test_inbox_logs_rejected_rows(caplog):
    with caplog.at_level(logging.WARNING):
        messages = load_inbox_messages(DATA_DIR / "inbox.csv")
    assert [m[0] for m in messages] == ["in-001", "in-002", "in-003", "in-006", "in-008", "in-009"]
    assert messages[0][1].startswith("Account: ACC-1001\n")
    assert "Rejected in-004: empty_body" in caplog.messages
    assert "Rejected row 10: missing_id" in caplog.messages


def test_main_dry_run_with_inbox_makes_no_client_or_db(tmp_path, caplog):
    db = tmp_path / "out.db"
    with patch("triage.cli.LLMClient") as llm_client, caplog.at_level(logging.INFO):
        assert main(["--inbox", str(DATA_DIR / "inbox.csv"), "--dry-run", "--limit", "2", "--db", str(db)]) == 0
    llm_client.assert_not_called()
    assert not db.exists()
    assert "Dry run: 2 messages would be triaged" in caplog.messages


@pytest.mark.parametrize(
    "argv, message",
    [
        ([], "give either a folder or --inbox"),
        (["data/messages", "--inbox", "data/inbox.csv"], "give either a folder or --inbox"),
        (["data/messages", "--limit", "0"], "--limit must be at least 1"),
    ],
)
def test_bad_arguments_exit_with_usage_error(argv, message, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(argv)
    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err
