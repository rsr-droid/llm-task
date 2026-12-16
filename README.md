# llm-task: Claude Agent SDK practice for the Indicium AI technical round

This branch is a practice codebase in the style of the interview: an existing skeleton with tasks on LLMs and agents in Python, where every model call goes through the Claude Agent SDK (`claude-agent-sdk`). It's one use case, a bank's support agent with subagents, built up in order and measured with evals. The tasks are in [TASKS.md](TASKS.md).

## Branches

| Branch | What it is |
|---|---|
| `sdk` | This track: 19 tasks on the Agent SDK, plus optional Tasks 0, 9b and 9c, from a first query to subagents, guardrails and evals, plus retrieval extras |
| `sdk-solutions` | Worked solutions. Try a task before you look |
| `level-1`, `level-2`, `level-3` | The earlier track, built mostly on the Messages API (`anthropic`), with SQL and retrieval extras. Useful for the foundations under the Agent SDK |

## How the interview works, and how to practise

The interview email says you drive in a hosted VS Code with a Claude Code terminal, the interviewer navigates, and they care more about how you approach problems, write software and communicate than how much you finish. A Glassdoor review says the task is building an agent and a subagent.

- **Unaided mocks:** 60 minutes with no Claude Code or AI autocomplete, only the docs below. This proves you know the SDK yourself.
- **Mocks as in the interview:** say "pairing mode" to Claude Code and direct it. Explain everything it writes.
- **Untimed practice:** Claude Code is a tutor by default here: [CLAUDE.md](CLAUDE.md) tells it to give hints, not answers.
- You're not expected to finish everything. Pick an order at the start and say why.

## Quick start

You need Python 3.10 or later.

1. Clone the repo and check out the track:
   ```bash
   git clone https://github.com/rsr-droid/llm-task.git && cd llm-task
   git checkout sdk
   ```
2. Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Install the dependencies and the project. `claude-agent-sdk` bundles the Claude Code CLI, so it's a download of about 180 MB.
   ```bash
   python -m pip install -r requirements.txt
   python -m pip install -e .
   ```
4. Add your Anthropic API key: `cp .env.example .env`, then put your key after `ANTHROPIC_API_KEY=`. For the retrieval tasks, also set a Voyage AI key, or run the local model: `python -m pip install "voyageai[local]"` and `VOYAGE_MODEL=voyage-4-nano`. The unit tests need no keys.
5. Run the tests: `python -m pytest`. The existing tests pass, and every task's tests fail until you complete it.

## Tests

| Command | What it does |
|---|---|
| `pytest` | Unit tests. Offline, free and fast. |
| `pytest tests/unit/test_task09_subagents.py` | One task's unit tests. |
| `pytest -m live` | Live tests against the real model with your key. Skipped if no key is set. |
| `pytest -m live -k task04` | One task's live test. |

**How the unit tests avoid the API:** every task calls `runner.run(prompt, options)` instead of `query()`. The `fake_run` fixture replaces it with `tests/fake_sdk.py`'s `FakeRun`, which plays back ready-made messages and records the options you sent. So the tests check your options, how you read messages and what your code does with them. The live tests check that the real model behaves: that it calls your tools, delegates and returns valid structured output.

## Running it

```bash
python -m triage.evals.trajectory --runs 3                 # what the orchestrator did on labelled cases (Task 12)
python -m triage.evals.trajectory --runs 3 --judge         # and how good its replies were (Task 13)
python -m triage.evals.calibration                         # judge vs human labels (Task 14)
python -m triage.evals.compare --runs 3                    # orchestrator prompt v1 vs v2 (Task 15)
python -m triage.evals.retrieval --keyword-only            # keyword baseline (Task 19)
python -m triage.evals.retrieval --k 3                     # keyword vs vector, needs Voyage (Task 19)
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
  runner.py          The one call to the Agent SDK; tests replace it (given)
  config.py          Settings from the environment and .env
  models.py          Pydantic models: TriageOutput, TriageResult, JudgeVerdict
  bank.py            Accounts, transactions and the escalation log
  tools.py           The bank's tools and the tool registry
  prompts.py         Prompt templates; the templates are in prompts/
  warmup.py          A basic agent with one tool you write (Task 0, optional warm-up)
  agent.py           Run a query and summarise it (Task 1)
  sdk_tools.py       The bank's tools served to the agent (Task 2)
  options.py         Options for a headless agent (Task 3), with hooks (Task 6)
  classify.py        Triage with structured output (Task 4)
  pipeline.py        Escalation rules in code (Task 5)
  hooks.py           Hooks (Task 6)
  permissions.py     A can_use_tool permission check (Task 7)
  chat.py            A multi-turn conversation with ClaudeSDKClient (Task 8), with subagents (Task 9c)
  subagents.py       Subagents and the orchestrator (Task 9), plus one of your own (Task 9b)
  assessment.py      Structured output from a tool-using agent (Task 10)
  debug_agent.py     A buggy agent to fix (Task 11, optional)
  embeddings.py      Voyage embeddings with a cache (Task 16)
  search.py          Chunking, keyword search and vector search (Task 17)
  policy_agent.py    A policy agent with a search tool and checked citations (Task 18)
  evals/             Trajectory eval, judge, calibration, prompt comparison (Tasks 12 to 15), retrieval eval (Task 19)
data/
  accounts.json, transactions.json   The bank's data
  trajectory_cases.jsonl             Labelled cases for the trajectory eval
  human_labels.jsonl                 Replies labelled pass or fail by a person
  policies/, retrieval_cases.jsonl   The bank's policies, and questions with the policy that answers each
  messages/                          Sample customer messages
tests/
  fake_sdk.py        FakeRun and helpers that build SDK messages
  fake_embedder.py   Fake embedder and Voyage client for the embedding tests
  unit/              Unit tests (test_existing_* pass from the start)
  live/              Tests against the real model
```

## Docs to keep open

- [Agent SDK overview](https://code.claude.com/docs/en/agent-sdk/overview) and [Python reference](https://code.claude.com/docs/en/agent-sdk/python)
- [Custom tools](https://code.claude.com/docs/en/agent-sdk/custom-tools), [permissions](https://code.claude.com/docs/en/agent-sdk/permissions) and [hooks](https://code.claude.com/docs/en/agent-sdk/hooks)
- [Structured outputs](https://code.claude.com/docs/en/agent-sdk/structured-outputs) and [subagents](https://code.claude.com/docs/en/agent-sdk/subagents)
- [Embeddings in Anthropic's docs](https://platform.claude.com/docs/en/build-with-claude/embeddings) and [Voyage AI embeddings](https://docs.voyageai.com/docs/embeddings)

Versions pinned in `requirements.txt`: `claude-agent-sdk` 0.2.190, `voyageai` 0.6.1 and `numpy` 2.5.5 (2.4.6 on Python 3.11 and 2.2.6 on 3.10, because newer numpy needs a newer Python).

## After a session

See [INTERVIEW.md](INTERVIEW.md) for the follow-up questions an interviewer is likely to ask on each task, a from-scratch mock, and a prompt that turns Claude chat into the interviewer.
