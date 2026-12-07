from unittest.mock import MagicMock, patch

from triage.cli import run
from triage.models import TriageResult


def test_run_triages_every_txt_file(tmp_path):
    (tmp_path / "a.txt").write_text("first")
    (tmp_path / "b.txt").write_text("second")
    (tmp_path / "notes.md").write_text("ignored")
    with patch("triage.cli.triage_and_store") as triage_and_store:
        triage_and_store.side_effect = lambda llm, repo, message_id, message: TriageResult(
            message_id=message_id, status="triaged", category="payments"
        )
        count = run(tmp_path, repo=MagicMock(), llm=MagicMock())
    assert count == 2
    assert [c.args[2] for c in triage_and_store.call_args_list] == ["a", "b"]
