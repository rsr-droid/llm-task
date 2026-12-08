# llm-task: pair-programming practice for the Indicium AI technical round

This is a practice codebase in the style of a live coding interview: an existing service with tasks to complete. It covers what Luke said the round would test: using LLMs, building and changing agents in Python, the Claude SDK, and evals. The tasks are in [TASKS.md](TASKS.md).

## Levels

Each level is a branch. Every level starts from the same codebase and has the same core tasks. Higher levels add more tasks; they don't make the core harder.

| Branch | Tasks | Evidence |
|---|---|---|
| `level-1` | The core: 15 tasks covering Luke's brief | Luke's description of the round |
| `level-2` | Level 1, plus SQL, messy data and command-line options | Indicium's own interview reports (Python and SQL) |
| `level-3` | Level 2, plus embeddings and retrieval, privacy filtering and async batches | General AI-engineer interview guides |

Each level has a matching `-solutions` branch. Try a task before you look.

## Rules for practice

- **Timed mocks:** 60 minutes, with no Claude Code and no AI autocomplete, as in the interview. Only the official docs (links below) may be open. Talk through what you're doing out loud.
- **Untimed practice:** use Claude Code as a tutor when you're stuck. [CLAUDE.md](CLAUDE.md) tells it to give hints, not answers.
- You're not expected to finish everything. Pick an order at the start and say why.

## Quick start

You need Python 3.10 or later.

1. Clone the repo and check out a level:
   ```bash
   git clone https://github.com/rsr-droid/llm-task.git && cd llm-task
   git checkout level-1
   ```
2. Create and activate a virtual environment (on a Mac, `python3` before activation; inside the venv, `python` works):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   which python        # should end in llm-task/.venv/bin/python
   ```
3. Install the dependencies and the project. `claude-agent-sdk` bundles the Claude Code CLI, so it's a download of about 180 MB.
   ```bash
   python -m pip install -r requirements.txt
   python -m pip install -e .
   ```
   Use `python -m pip`, not plain `pip`: a shell alias such as `pip -> /usr/local/bin/pip3` bypasses the venv.
4. Add your Anthropic API key:
   ```bash
   cp .env.example .env
   ```
   Then put your key after `ANTHROPIC_API_KEY=` in `.env`. That file is git-ignored, so it can't be committed.

   For the Level 3 embedding tasks, also do one of these (the unit tests need neither):
   - put a Voyage AI API key after `VOYAGE_API_KEY=`, or
   - run the open-weight model locally with no key: `python -m pip install "voyageai[local]"` (this installs PyTorch, a large download) and set `VOYAGE_MODEL=voyage-4-nano`.

5. Run the tests:
   ```bash
   python -m pytest
   ```
   `python -m pytest` always uses the venv's pytest. If you prefer plain `pytest` and `which pytest` doesn't point into `.venv`, run `rehash` (zsh) or `hash -r` (bash).
   The existing tests pass and every task's tests fail until you complete it.

## Tests

| Command | What it does |
|---|---|
| `pytest` | Unit tests. Offline, free and fast, using a fake API server. |
| `pytest tests/unit/test_task05_agent_loop.py` | One task's unit tests. |
| `pytest -m live` | Live tests against the real Anthropic API with your key. Skipped if no key is set. |
| `pytest -m live -k task03` | One task's live test. |
| `pytest -m live -k "task19 or task20"` | Live Voyage tests. Skipped without a Voyage key or local model. |

**How the fake API server works:** `tests/fake_anthropic.py` plugs into the real `anthropic.Anthropic` client through an HTTP mock transport. Your code uses the real SDK: real request building, real response objects, real errors and real `messages.parse`. Each test queues the responses the "API" will send. The fake also rejects requests that break the Messages API's tool-use rules, with the same 400 error the real API returns. So if you forget a `tool_result`, or put text before one, the test fails as production would.

**What the live tests check:** behaviour that should hold on every run against the real model. For example, Claude calls your tool, `messages.parse` returns a valid model, and the Agent SDK run finishes within its turn limit. They use `claude-sonnet-5-5` by default (set `TRIAGE_MODEL` to change it) with small token limits, so a full run costs a few pence.

## Running the service

```bash
python -m triage.cli data/messages --db triage.db                      # triage every message (Task 3)
python -m triage.evals.run_evals --limit 5                             # golden set (Task 12)
python -m triage.evals.run_evals --limit 5 --judge                     # with reply judging (Task 13)
python -m triage.evals.calibration                                     # judge vs human labels (Task 14)
python -m triage.evals.compare --runs 3 --limit 6                      # prompt v1 vs v2 (Task 15)
python -m triage.evals.compare --baseline triage_system_v1 --candidate triage_system_v3 --runs 3 --limit 12   # your own prompt (optional task)
python -m triage.cli --inbox data/inbox.csv --dry-run                  # check the CSV export (Tasks 17 and 18)
python -m triage.cli --inbox data/inbox.csv --limit 3 --db triage.db   # triage the first three (Task 18)
python -m triage.evals.retrieval --keyword-only                        # keyword baseline (Task 22)
python -m triage.evals.retrieval --k 3                                 # keyword vs vector, needs Voyage (Task 22)
python -m triage.batch data/messages --concurrency 3                   # async batch with cost (Task 24)
```

## Formatting and linting

```bash
isort .
black .
flake8 .
```

## Repository contents

```
src/triage/
  config.py          Settings from the environment and .env
  models.py          Pydantic models: TriageOutput, TriageResult, JudgeVerdict
  bank.py            Account and transaction data, and the escalation log
  repository.py      SQLite storage for triage results
  tools.py           Tool definitions and registry (Task 6)
  llm.py             LLMClient wrapper (Tasks 1 and 4)
  retry.py           Retries with backoff (Task 4)
  prompts.py         Prompt templates (Task 2); the templates are in prompts/
  reply.py           Drafted replies (Task 2)
  classify.py        Structured-output triage (Task 3)
  agent.py           Tool-use loop (Task 5)
  pipeline.py        Escalation rules in code (Task 7)
  summary_agent.py   A colleague's agent with bugs (Task 8)
  session.py         Multi-turn chat session (Task 9)
  sdk_agent.py       Claude Agent SDK version (Tasks 10 and 11)
  cli.py             Triage a folder of messages or a CSV export (Task 18)
  reports.py         SQL reports over stored results (Task 16)
  ingest.py          Loading a messy CSV export (Task 17)
  embeddings.py      Voyage embeddings with a cache (Task 19)
  search.py          Chunking, keyword search and vector search (Task 20)
  policy_qa.py       Cited answers from the policies, and a search tool (Task 21)
  privacy.py         Removing personal details (Task 23)
  batch.py           Async batch triage with a cost report (Task 24)
  evals/             Eval runner, judge, calibration and prompt comparison (Tasks 12 to 15), retrieval eval (Task 22)
data/
  messages/          Customer messages
  accounts.json      Accounts
  transactions.json  Transactions
  golden_set.jsonl   Eval cases with expected answers
  human_labels.jsonl Replies labelled pass or fail by a person
  inbox.csv          A messy export from the old inbox (Task 17)
  policies/          The bank's policies, for retrieval
  retrieval_cases.jsonl  Questions with the policy that answers each
tests/
  fake_anthropic.py  The fake API server (sync and async clients)
  fake_embedder.py   Fake embedder and Voyage client for the embedding tests
  unit/              Unit tests (test_existing_* pass from the start)
  live/              Tests against the real API
```

## Docs to keep open

- [Messages API](https://platform.claude.com/docs/en/api/messages)
- [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
- [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [Errors](https://platform.claude.com/docs/en/api/errors)
- [Agent SDK, Python reference](https://code.claude.com/docs/en/agent-sdk/python)
- [Python `sqlite3`](https://docs.python.org/3/library/sqlite3.html), [`csv`](https://docs.python.org/3/library/csv.html), [`argparse`](https://docs.python.org/3/library/argparse.html) and [`datetime`](https://docs.python.org/3/library/datetime.html)
- [Embeddings in Anthropic's docs](https://platform.claude.com/docs/en/build-with-claude/embeddings) and [Voyage AI embeddings](https://docs.voyageai.com/docs/embeddings)
- [Python SDK: Async usage](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python#async-usage) and Python [`asyncio`](https://docs.python.org/3/library/asyncio-task.html)
- [Pricing](https://platform.claude.com/docs/en/about-claude/pricing)

Versions pinned in `requirements.txt`: `anthropic` 2.17.0, `claude-agent-sdk` 0.2.190, `voyageai` 0.6.1 and `numpy` 2.5.5.

## After a session

See [INTERVIEW.md](INTERVIEW.md) for the follow-up questions an interviewer is likely to ask on each task, and for a prompt that turns Claude chat into the interviewer for a mock.
