# Tasks: Level 3

Level 3 is the 15 core tasks from Level 1 and the three Level 2 tasks, plus Tasks 19 to 24 at the end. Level 1 covers what Luke said the round tests. Level 2 adds Python and SQL fundamentals from Indicium's own interview reports. Level 3 adds retrieval-augmented generation (RAG), which general guides to AI engineer interviews list often but nobody has reported from Indicium: embeddings, vector and hybrid search, cited answers, and evals for both retrieval and answers. They're extra questions, not harder ones.

Anthropic doesn't offer an embedding model, and its docs point to Voyage AI, so Tasks 19 to 23 use the `voyageai` package. The unit tests don't need a Voyage key. See the README for running the live tests with a key or a local model.
## Background

Northgate Bank (made up) receives customer messages by email and chat. This repository is the start of a service that triages each message with Claude, lets a support agent look things up with tools, escalates risky cases to a person, and measures itself with evals.

Some of the code already works: the data models, the SQLite repository, the bank data, the tool registry, the command-line runner and the fake API server used by the tests. The tasks below add the parts that use Claude.

There are more tasks than fit in an hour, as in the real interview. Before you start, pick an order and say why. Each task says what it builds on: Tasks 1 and 8 need nothing else, and Task 2's `render_prompt` is used almost everywhere. Each task names the files to change and the test file that checks it. Run one task's tests with, for example, `pytest tests/unit/test_task05_agent_loop.py`.

For every task:

- All existing tests must keep passing.
- Add or extend tests where a requirement isn't covered.
- Run `isort .`, `black .` and `flake8 .` and fix anything they report.
- Log and print messages exactly as written here, including punctuation.
- When a task is done, run its live test against the real API (see the README).
- Some tests replace a module-level name with a mock (for example `triage.evals.run_evals.judge_reply`). Those imports are already at the top of the file; keep them there rather than importing inside a function.

## Use of LLMs

### Task 1: First call to the Messages API

File: `src/triage/llm.py`. Tests: `test_task01_llm_client.py`. Builds on: nothing; you can start here.

Implement `LLMClient.complete(messages, system=None, max_tokens=None)`.

1. A string for `messages` means a single user message: `[{"role": "user", "content": <string>}]`. A list is sent as it is.
2. Send `model` and `max_tokens` from `self.settings`. A `max_tokens` argument overrides the setting.
3. Send `system` only when one is given.
4. Return a `Completion` with the text of every `text` block joined together (ignore other block types), the `stop_reason`, and the input and output token counts.
5. Add the response's usage to `self.usage` with `self.record_usage(response)`.
6. If `stop_reason` is `"max_tokens"`, log the warning `Response truncated at max_tokens`.

### Task 2: Prompt templates and a drafted reply

Files: `src/triage/prompts.py`, `src/triage/reply.py`. Tests: `test_task02_prompts_and_reply.py`. Builds on: Task 1 (`draft_reply` calls `llm.complete`).

1. `render_prompt(name, **variables)` loads `src/triage/prompts/<name>.txt` and fills in its `$variables` with `string.Template`. Strip leading and trailing whitespace from the result.
2. A missing prompt file raises `PromptError("Unknown prompt '<name>'")`.
3. A missing variable raises `PromptError("Missing variable '<variable>' for prompt '<name>'")`.
4. `draft_reply(llm, message, customer_name, category)` uses `reply_system` as the system prompt and `reply_user` (filled with `customer_name`, `category` and `message`) as the user message, calls `llm.complete`, and returns the text stripped of surrounding whitespace.

### Task 3: Classify and extract with structured output

File: `src/triage/classify.py`. Tests: `test_task03_classify.py`. Builds on: Task 2 (`render_prompt`).

Implement `triage(llm, message_id, message, prompt_name="triage_system_v1")` and `triage_and_store(llm, repo, message_id, message)`.

1. Call `llm.client.messages.parse` with `output_format=TriageOutput`, the model and `max_tokens` from `llm.settings`, the system prompt rendered from `prompt_name`, and the message as the only user message.
2. On success, return a `TriageResult` with `status="triaged"`, the `message_id` and every field from the parsed output.
3. Never raise because of bad model output. If the output isn't valid for `TriageOutput` (invalid JSON or a value outside the schema), return `status="needs_review"` with `review_reason="invalid_output"`. If the response stops for any reason other than `end_turn` and you can still read it, use `review_reason="stop_reason=<stop_reason>"`.
4. Record token usage for every successful response.
5. Don't catch API errors such as authentication failures; let them propagate.
6. `triage_and_store` triages the message, saves the result with `repo.save`, and returns it.

### Task 4: Handle API errors with retries

Files: `src/triage/retry.py`, `src/triage/llm.py`. Tests: `test_task04_retry.py`. Builds on: Task 1 for requirement 8.

Implement `call_with_retry(fn, *, max_attempts=4, base_delay=1.0, max_delay=20.0, sleep=None, rng=None)`. The client is created with `max_retries=0`, so these retries are the only ones.

1. Call `fn()` and return its result.
2. Retry only the errors in `RETRYABLE_ERRORS`: rate limits (429), server errors and overload (5xx, including 529), timeouts and connection errors. Any other error is raised straight away.
3. Before retry `n` (counting from 1), wait `min(max_delay, base_delay * 2 ** (n - 1))`, multiplied by `1 + 0.1 * rng()` for jitter.
4. If the error's response has a `retry-after` header, wait that many seconds instead, capped at `max_delay`. The `_retry_after_seconds(error)` helper reads it: the header as a float, or `None` if there's no response, no header, or the value isn't a number.
5. Before each wait, log the warning `Retrying after <ErrorClassName> (attempt <n> of <max_attempts>)`.
6. After `max_attempts` failed attempts, raise the last error.
7. `sleep` and `rng` default to `time.sleep` and `random.random`, looked up at call time so tests can replace them.
8. Make `LLMClient.complete` send its request through `call_with_retry`.

## Agents in Python (Messages API)

### Task 5: Finish the tool-use loop

File: `src/triage/agent.py`. Tests: `test_task05_agent_loop.py`. Builds on: Task 2 (`render_prompt`).

Implement `run_agent(llm, registry, user_message=None, *, messages=None, system=None, max_turns=6)` and `execute_tool(registry, name, tool_input)`.

1. Start from a copy of `messages`, if given (don't change the caller's list), and append `user_message` as a user message, if given.
2. Every request sends `tools=registry.definitions()`, the system prompt (default: `agent_system`), and the model and `max_tokens` from settings. Record usage for every response.
3. When `stop_reason` is `"tool_use"`, append the assistant message with all of its content, run every `tool_use` block in order, and append one user message containing a `tool_result` block for each one, with the matching `tool_use_id`.
4. `execute_tool` returns `(json.dumps(result), False)` on success. Any exception, including an unknown tool or wrong arguments, returns `(str(error), True)` instead of raising. Send errors with `"is_error": True`.
5. For any other `stop_reason`, append the assistant message and return an `AgentResult` with the joined text, the `stop_reason`, the number of API calls (`turns`), every `ToolCall` and the full `messages` list.
6. Make at most `max_turns` API calls. If the last allowed call still asks for tools, stop without running them and return `stop_reason="max_turns"` and empty text.

### Task 6: Add a tool

File: `src/triage/tools.py`. Tests: `test_task06_new_tool.py`. Builds on: Task 5 for the test that the agent calls the tool.

Add a `get_card_status` tool to `build_registry`.

1. It takes one required string argument, `account_id`.
2. It returns `{"account_id", "card_last4", "card_status"}` for the account.
3. An unknown account raises `ToolError("No account with ID <account_id>")`.
4. Write a description of at least 40 characters that tells the model when to use it.
5. Register it so the agent can call it.

### Task 7: Control the agent with rules in code

File: `src/triage/pipeline.py`. Tests: `test_task07_escalation_rules.py`. Builds on: Tasks 3 and 5.

Implement `handle_message(llm, registry, escalations, message_id, message)`. The model can't be trusted to escalate every risky case, so the rules live in code.

1. Triage the message first (Task 3). Use `"UNKNOWN"` when there's no account ID.
2. If the result is `needs_review`, don't run the agent. Escalate with reason `Needs human review: <review_reason>` and priority `medium`.
3. Otherwise, run the agent (Task 5) with this user message: the original message, a blank line, then `Triage: category=<category>, urgency=<urgency>`.
4. After the agent finishes, if the category is `fraud` or `needs_escalation` is true, and the account has no escalation yet: escalate with reason `Automatic: suspected fraud` and priority `high` for fraud, or otherwise with reason `Automatic: flagged for escalation by triage` and the triage urgency as the priority.
5. Never escalate the same account twice in one call.
6. Log every automatic escalation at INFO level as `Auto-escalated <account_id>: <reason>`.
7. Return a `HandleResult` with the triage result, the agent result (`None` if it didn't run) and whether you auto-escalated.

### Task 8: Debug an agent

File: `src/triage/summary_agent.py`. Tests: `test_task08_debug_summary_agent.py`. Builds on: nothing; you can start here.

A colleague wrote `summarise_account`. The support team reports:

> "It crashes whenever Claude asks for two tools at once, and sometimes with a 400 error about tool_result blocks. When an account doesn't exist, the whole request fails. Once it seemed to run forever and ran up a bill. Some summaries come back empty or crash with an AttributeError."

1. Find and fix every cause. Explain each bug before you fix it.
2. Cap the loop at 5 API calls. If it hasn't finished by then, return `Summary unavailable: the agent did not finish.`
3. If the response stops for a reason other than `tool_use`, return its text, even if it was truncated.
4. Record token usage for every response.

### Task 9: Keep conversation state across turns

File: `src/triage/session.py`. Tests: `test_task09_session.py`. Builds on: Task 5, and Task 6 for one test (it calls `get_card_status`).

1. `ChatSession.send(text)` runs the agent with the whole conversation so far, keeps the returned messages (including tool calls and tool results) and returns the reply text.
2. After each turn, trim the history to at most `max_messages` by dropping the oldest messages. The history must always start with a user message that isn't a tool result, so a `tool_use` is never separated from its `tool_result`. Two helpers split this up: `_is_fresh_user_turn(message)` says whether a message is a user turn the customer typed rather than tool results, and `ChatSession._trim()` does the trimming.
3. `reset()` clears the history.

## Claude Agent SDK

Luke said "Claude SDK", which could mean the Messages API client (`anthropic`) or the Claude Agent SDK (`claude-agent-sdk`), so both are covered.

### Task 10: Port the agent to the Agent SDK

File: `src/triage/sdk_agent.py`. Tests: `test_task10_sdk_agent.py`. Builds on: Task 2 (`render_prompt`).

1. `sdk_tool_name(name)` returns the name Claude sees for one of our tools: `mcp__bank__<name>`.
2. `build_sdk_tools(registry)` wraps every registry tool with the `@tool` decorator, using the same name, description and input schema. On success, a wrapped tool returns `{"content": [{"type": "text", "text": <json>}]}`. On any exception, it returns the error message as text with `"is_error": True`. The `_wrap(tool)` helper wraps one registry tool; `build_sdk_tools` calls it for each.
3. `build_options(registry, settings, audit_log=None)` returns `ClaudeAgentOptions` for a headless run:
   - one in-process MCP server named `bank` (`create_sdk_mcp_server`);
   - no built-in Claude Code tools (`tools=[]`);
   - every bank tool in `allowed_tools`;
   - `permission_mode="dontAsk"`;
   - no settings files (`setting_sources=[]`);
   - `max_turns=8` and `max_budget_usd=0.50`;
   - the `agent_system` prompt and `settings.model`;
   - `hooks=build_hooks(...)`.
4. `run_sdk_agent(prompt, registry, settings, audit_log=None)` runs `query()` with those options and returns `summarise_run` of every message it yields.
5. `summarise_run(messages)` returns an `SdkRunResult`:
   - its text is the `ResultMessage`'s `result`, or the last assistant text if `result` is `None`;
   - `num_turns`, `total_cost_usd` and `is_error` come from the `ResultMessage`;
   - `tool_calls` lists the names of every `ToolUseBlock`, in order;
   - with no `ResultMessage`, `is_error` is true.

### Task 11: Hooks

File: `src/triage/sdk_agent.py`. Tests: `test_task11_hooks.py`. Builds on: Task 10.

1. `require_escalation_reason` is a PreToolUse hook. If the escalation's `reason` is shorter than 10 characters once stripped, it denies the call with the reason `Escalations need a specific reason of at least 10 characters.` Otherwise it returns `{}`.
2. `make_audit_hook(audit_log)` returns a PostToolUse hook that appends `{"tool": <tool_name>, "input": <tool_input>}` to `audit_log` and returns `{}`.
3. `build_hooks(audit_log)` applies `require_escalation_reason` only to `mcp__bank__escalate_to_human`, and the audit hook to every tool.

## Evals

### Task 12: An eval runner

File: `src/triage/evals/run_evals.py`. Tests: `test_task12_eval_runner.py`. Builds on: Task 3.

1. `check_case(case, result)` checks category, urgency and escalation against the golden case. A `needs_review` result fails all three. A case passes when category and escalation are both right; urgency is reported separately.
2. `evaluate(llm, cases, prompt_name)` triages every case and checks it.
3. `build_report(results)` returns:
   - `cases`, `passed`, `pass_rate` and `urgency_accuracy`;
   - `by_category`: for each expected category, sorted by name, `{"cases", "passed", "pass_rate"}`;
   - `failures`: the IDs of the failing cases.

   An empty list raises `ValueError`.
4. `format_report(report)` returns exactly this, with percentages to one decimal place, and `Failures: none` when there are none:

   ```
   Cases: 3  Passed: 2  Pass rate: 66.7%
   Urgency accuracy: 66.7%
   By category:
     card_issue: 1/1 (100.0%)
     fraud: 1/2 (50.0%)
   Failures: g02
   ```

5. `python -m triage.evals.run_evals` accepts `--golden PATH`, `--limit N` (first N cases), `--prompt NAME` and `--out PATH`. It creates the client with `LLMClient()`, with no arguments, because the test replaces `LLMClient` in this module. It prints the report, then `Tokens: <in> in, <out> out over <calls> calls`. With `--out`, it writes the report plus every case result as JSON, creating the folder if needed.

### Task 13: An LLM judge

Files: `src/triage/evals/judge.py`, `src/triage/evals/run_evals.py`. Tests: `test_task13_judge.py`. Builds on: Task 2, and Task 12 for the `--judge` flag.

1. `judge_reply(llm, message, reply)` sends the `judge_rubric` prompt (filled with `message` and `reply`) as the user message, with `settings.judge_model`, `max_tokens=512` and `output_format=JudgeOutput`.
2. Return a `JudgeVerdict` with `passed`, `score` and `reasons`.
3. Never raise because of bad judge output. Invalid output, or a score outside 1 to 5, gives `JudgeVerdict(passed=False, score=0, reasons="", error="invalid_output")`. A readable response that stops for another reason gives `error="stop_reason=<stop_reason>"`.
4. `judge_replies(llm, cases, results)` drafts a reply for every case (Task 2, with customer name `Customer` and the triaged category, or `unknown`) and judges it. It returns `{"judge_pass_rate", "judge_errors"}`, with errors left out of the pass rate.
5. Add a `--judge` flag to the runner. With it, the report gains a last line: `Judge pass rate: 50.0% (errors: 1)`.

### Task 14: Calibrate the judge against human labels

File: `src/triage/evals/calibration.py`. Tests: `test_task14_calibration.py`. Builds on: Task 13 for `calibrate` (its unit test replaces the judge with a mock).

1. `agreement(a, b)` is the share of positions where the two label lists match.
2. `cohens_kappa(a, b)` is Cohen's kappa for two raters giving pass or fail labels. If the expected agreement is exactly 1, return `1.0`.
3. Lists of different lengths, or empty lists, raise `ValueError`. Put this check in the `_check_pair(a, b)` helper and call it at the start of `agreement` and `cohens_kappa`.
4. `calibrate(llm, labels)` judges every labelled reply and returns a `CalibrationReport`. Judge errors are left out of `n`, agreement and kappa, and listed in `errors`. The IDs where the judge and the human disagree go in `disagreements`.
5. `python -m triage.evals.calibration` prints three lines in this format (the numbers are an example):

   ```
   Labels: 12  Agreement: 91.7%  Kappa: 0.83
   Disagreements: h03
   Judge errors: none
   ```

### Task 15: Compare prompt versions

File: `src/triage/evals/compare.py`. Tests: `test_task15_compare.py`. Builds on: Task 12.

1. `run_prompt(llm, cases, prompt_name, runs)` returns the pass rate of `prompt_name` on the same cases for each of `runs` runs. If `runs` is less than 1, raise `ValueError`. For each run, call `evaluate(llm, cases, prompt_name)` with positional arguments, then `build_report`; the test checks those calls.
2. `summarise(rates)` returns the mean, lowest and highest rate. An empty list raises `ValueError`.
3. `is_regression(baseline, candidate, threshold=0.05)` is true when the candidate's mean is more than `threshold` below the baseline's.
4. `format_comparison(name_a, rates_a, name_b, rates_b, threshold)` returns one line per prompt, then a verdict:

   ```
   v1: mean 95.0% (min 90.0%, max 100.0%) over 2 runs
   v2: mean 75.0% (min 70.0%, max 80.0%) over 2 runs
   REGRESSION: v2 is 20.0 points below v1
   ```

   or `No regression`.
5. `python -m triage.evals.compare --baseline NAME --candidate NAME --runs N --limit N --threshold X` prints the comparison and exits with status 1 on a regression, otherwise 0.

### Optional task: Write and test your own prompt

File: `src/triage/prompts/triage_system_v3.txt` (new). Tests: none, because the evals are the test and they call the real API. Builds on: Tasks 12 and 15.

A unit test can't tell you whether a prompt is good: the fake API returns whatever the test queued. The way to show a prompt works is to measure it on the golden set.

1. Before you run anything, read `triage_system_v2.txt`. List what it leaves out that `TriageOutput` and the golden set need, and predict which cases it will get wrong.
2. Without looking at `triage_system_v1.txt`, write `triage_system_v3.txt`: the role, what each category means, how to choose the urgency, when to escalate, and how to fill the other fields. It's filled in with `string.Template` and has no variables, so write `$$` for a literal dollar sign.
3. Run it on the golden set with `python -m triage.evals.run_evals --prompt triage_system_v3`, and read every failing case. Is the prompt unclear, or is the expected answer debatable?
4. Change one thing at a time, and compare against v1 with `python -m triage.evals.compare --baseline triage_system_v1 --candidate triage_system_v3 --runs 3 --limit 12`. On the default model, Haiku 5.5, a run costs a few pence.
5. Stop when the comparison reports no regression. Then explain out loud, as you would to an interviewer, which change made the biggest difference and how you know it wasn't noise. With 12 cases, one case is about 8 points.

## Level 2: Python and SQL fundamentals

### Task 16: SQL reports

File: `src/triage/reports.py`. Tests: `test_task16_sql_reports.py`. Builds on: nothing; the tests save results directly.

Write each function as one SQL query over the connection from `TriageRepository.connection`. `load_accounts` already copies the bank's accounts into an `accounts` table. The tables are defined in the starter code: `triage_results` by `SCHEMA` in `src/triage/repository.py`, and `accounts` by `ACCOUNTS_SCHEMA` in `reports.py`. `category`, `urgency` and `account_id` can be NULL, for example on a `needs_review` result.

1. `category_counts(conn)` returns `(category, count)` for results with `status = 'triaged'`, most common first, with ties ordered by category name.
2. `escalation_rate(conn)` returns the share of triaged results with `needs_escalation = 1`, or `0.0` when there are none. Compute it in SQL.
3. `escalations_by_plan(conn)` returns `(plan, messages, escalated)` for every plan in `accounts`, ordered by plan. Count only triaged results, and include plans with no messages as `(plan, 0, 0)`.
4. `review_queue(conn, limit=10)` returns the IDs of results that are `needs_review` or flagged for escalation, ordered by urgency (`high`, `medium`, `low`, then none) and then message ID, at most `limit` of them.
5. Pass values such as `limit` as query parameters (`?`), never by formatting them into the SQL string.

### Task 17: Load a messy CSV export

File: `src/triage/ingest.py`. Tests: `test_task17_ingest.py`. Builds on: nothing.

`data/inbox.csv` is an export from the bank's old inbox. Open it and look before you write anything.

1. `normalise_header(name)` turns a header like `" Message ID "` into `message_id`: strip it, lower-case it, and join the words with underscores.
2. `normalise_account(raw)` turns `acc-1002`, `ACC 1003`, `1004` or `acc1005` into `ACC-1002` and so on. Anything that isn't exactly four digits, with an optional `ACC` prefix, becomes `None`.
3. `parse_date(raw)` accepts any format in `DATE_FORMATS` and returns `None` for anything else.
4. `load_inbox(path)` reads the file, which starts with a byte-order mark, and returns an `IngestResult`. A missing required column raises `ValueError("Missing column: <name>")`.
5. Check each row in this order, and reject it with the first reason that applies. Row numbers count data rows from 1, as CSV records rather than lines in the file (a quoted body can span two lines).
   - `bad_row`: the row has too many or too few fields;
   - `missing_id`: there's no message ID;
   - `duplicate_id`: that message ID has already been kept;
   - `empty_body`: the body is blank once stripped;
   - `bad_date`: the date can't be parsed;
   - `duplicate_content`: the same normalised account and body as a kept message, ignoring case and extra whitespace.
6. Kept messages have the body stripped and the account normalised, and are sorted by `received_at`, then message ID.
7. `to_message_text(message)` returns `Account: <account_id>`, a newline and the body, or just the body when there's no account.

### Task 18: Command-line options

File: `src/triage/cli.py`. Tests: `test_task18_cli_options.py`. Builds on: Task 17, and Task 3 for real runs.

1. `run_messages(messages, repo, llm, *, dry_run=False, limit=None)` handles `(message_id, text)` pairs. With `limit`, it handles only the first `limit` messages. It returns how many it handled.
2. In a normal run, it triages and stores each message and logs `<message_id>: <status> <category>` at INFO level. There's no trailing space when there's no category.
3. In a dry run, it makes no API calls and writes nothing. It logs `Would triage <message_id>` for each message, then `Dry run: <n> messages would be triaged`.
4. `load_inbox_messages(path)` returns `(message_id, text)` for every kept row of a CSV export, using `to_message_text`. It logs a warning for every rejected row: `Rejected <message_id>: <reason>`, or `Rejected row <n>: <reason>` when the row has no ID.
5. `main` accepts either a folder or `--inbox PATH`, plus `--limit N` and `--dry-run`. If it gets both a folder and `--inbox`, or neither, it exits with a usage error containing `give either a folder or --inbox`. `--limit` below 1 gives a usage error containing `--limit must be at least 1`.
6. A dry run from `main` creates neither an `LLMClient` nor a database file.
7. Keep `run(folder, repo, llm)` working; the existing tests use it.

## Level 3: Retrieval (RAG)

### Task 19: Embeddings with a cache

File: `src/triage/embeddings.py`. Tests: `test_task19_embeddings.py`. Builds on: nothing.

Read the [Voyage embeddings docs](https://docs.voyageai.com/docs/embeddings) first, especially `input_type`. Only `VoyageEmbedder` is specific to Voyage. Everything else in Level 3 works through the `Embedder` protocol (texts in, one vector per text out), so changing provider means writing one new wrapper.

1. `VoyageEmbedder.embed(texts, input_type)` calls `self.client.embed(batch, model=self.model, input_type=input_type)` and returns one vector per text, in order.
2. Send at most `batch_size` texts per request. An empty list makes no request.
3. Count requests in `self.calls` and add each result's `total_tokens` to `self.total_tokens`.
4. `input_type` must be `"document"` or `"query"`; anything else raises `ValueError`.
5. `CachedEmbedder.key(text, input_type)` is the SHA-256 hex digest of `<model>`, a newline, `<input_type>`, a newline and the text, where `<model>` is the inner embedder's `model` attribute or `""` if it has none.
6. `CachedEmbedder.embed` sends only texts that aren't cached, in one call to the inner embedder, and sends each distinct text once even if it appears twice. It returns vectors for all the texts, in order.
7. Count `self.hits` and `self.misses`: a text found in the cache, or repeated within the same call, is a hit; each text sent to the inner embedder is a miss.
8. With a `cache_path`, save the cache as JSON after every call that embedded something, creating the folder if needed, and load it in `__init__`.

### Task 20: Chunking and vector search

File: `src/triage/search.py`. Tests: `test_task20_search.py`. Builds on: Task 19 for real embeddings; the tests use a fake embedder.

`load_policies`, `chunk_all` and `KeywordIndex` (a TF-IDF baseline) already work.

1. `chunk_policy(policy_id, text, max_chars=500)` splits the text into paragraphs at blank lines and collapses the whitespace inside each paragraph to single spaces.
2. A paragraph longer than `max_chars` is split at sentence ends (`.`, `!` or `?` followed by whitespace) and the sentences are packed into pieces of at most `max_chars`, joined by a single space. A single sentence longer than that stays whole.
3. Then merge neighbouring pieces, joined by a blank line, as long as the result is at most `max_chars`.
4. Chunk IDs are `<policy_id>#1`, `<policy_id>#2` and so on.
5. `VectorIndex.add(chunks)` embeds the chunk texts with `input_type="document"` and appends them. `search(query, k, min_score)` embeds the query with `input_type="query"`.
6. Rank by cosine similarity: normalise the vectors to unit length (the `_normalise(matrix)` helper, one vector per row), then take dot products. Don't assume the embedder normalises (the test one doesn't). A zero vector must not cause a division by zero: leave it as zeros.
7. Return at most `k` `Hit`s with a score of at least `min_score`, best first, with ties in the order the chunks were added. An empty index returns `[]`.

### Task 21: Answer from the policies, with citations

Files: `src/triage/policy_qa.py`, `src/triage/prompts/policy_qa_*.txt`. Tests: `test_task21_policy_qa.py`. Builds on: Tasks 1 and 2; Task 5 for the tool. Any object with a `search` method works as the index, so you can use `KeywordIndex` without Voyage.

1. `answer_policy_question(llm, index, question, k=3, min_score=0.3)` searches the index with those values. With no hits, it returns `PolicyAnswer(NOT_FOUND)` without calling the API.
2. Otherwise it renders `policy_qa_user` with `context` (each hit as `[<chunk id>]`, a newline and the chunk text, separated by blank lines) and `question`, and sends it with the `policy_qa_system` prompt.
3. If the model replies with exactly `NOT_FOUND`, return that.
4. Keep only citations (`[<chunk id>]`, matched by `CITATION`) to chunks that were retrieved, in order of first appearance, without repeats.
5. If no valid citation is left, log the warning `Uncited answer replaced with not-found` and return `NOT_FOUND`. Otherwise return the model's text, the citations and the hits.
6. `add_policy_tool(registry, index)` registers a `search_policies` tool with a required `query` and an optional `k` (1 to 5, default 3). It returns `{"results": [...]}`, each result with `id`, `policy`, `text` and `score` (rounded to 3 places). A blank query raises `ToolError`.

### Task 22: Evaluate retrieval

File: `src/triage/evals/retrieval.py`. Tests: `test_task22_retrieval_eval.py`. Builds on: Task 20 for the vector index; the tests use a stub index.

`data/retrieval_cases.jsonl` has 16 questions, each with the policy that answers it. Cases r13 to r16 are paraphrases that share few words with the policies.

1. `first_correct_rank(index, case, k)` returns the 1-based rank of the first hit from `expected_policy` in the top `k`, or `None`.
2. `recall_at_k` is the share of cases with a correct hit in the top `k`. `mean_reciprocal_rank` is the mean of `1 / rank`, counting a miss as 0. Both raise `ValueError` for no cases.
3. `misses` returns the IDs of cases with no correct hit in the top `k`, in case order.
4. `format_comparison(indexes, cases, k)` prints one line per index, in the order given:

   ```
   keyword: recall@3 81.2%  MRR 0.71  misses: r13, r14, r15
   ```

   with `misses: none` when there aren't any.
5. `python -m triage.evals.retrieval --k 3` compares the keyword index with a vector index that uses `CachedEmbedder(VoyageEmbedder(), EMBEDDING_CACHE)`, so a second run makes no Voyage calls. `--keyword-only` skips the vector index. Without `VOYAGE_API_KEY` and without a local model, it exits with a usage error that says how to fix it.

### Task 23: Hybrid search

Files: `src/triage/hybrid.py`, and `main` in `src/triage/evals/retrieval.py`. Tests: `test_task23_hybrid.py`. Builds on: Tasks 20 and 22; the tests use stub indexes and the fake embedder.

Keyword search finds exact terms that embeddings can blur; vector search finds paraphrases that share no words with the policy. Hybrid search runs both and merges the two rankings with reciprocal rank fusion (RRF). RRF uses each chunk's position in each ranking rather than its score, so the two indexes' scores don't need to be on the same scale.

1. `reciprocal_rank_fusion(rankings, rrf_k=60)` takes rankings of `Hit`s, each best first, and returns one ranking. A chunk's fused score is the sum of `1 / (rrf_k + rank)` over the rankings it appears in, with `rank` counting from 1. Match chunks by `chunk.id`.
2. Return one `Hit` per chunk with its fused score, best first. Ties keep the order in which the chunks first appear, reading the first ranking and then the second.
3. `HybridIndex.add(chunks)` adds the chunks to both indexes.
4. `HybridIndex.search(query, k=3, min_score=0.0)` asks each index for `max(k, self.candidates)` hits with the same `min_score`, drops hits with a score of 0 or less (they share nothing with the query), fuses the two rankings with `self.rrf_k`, and returns the top `k`. Each index applies `min_score` to its own scores, because fused scores are on a different scale.
5. In `main` in `retrieval.py` (Task 22), when the vector index is built, add a third line, `hybrid`, using `HybridIndex(keyword, vector)`. Both indexes already hold the chunks, so don't add them again.

For example, if the keyword index ranks chunks a, b, c and the vector index ranks b, c, d, then b scores `1/62 + 1/61`, c `1/63 + 1/62`, a `1/61` and d `1/63`, so the top two are b and c.

### Task 24: Check that answers are supported by their sources

File: `src/triage/evals/grounding.py`. Tests: `test_task24_grounding.py`. Builds on: Task 21 for the answers and Task 22 for the questions; the judge works like Task 13's.

Task 21 checks that an answer cites an extract it retrieved, but not that the extract says what the answer claims: a real citation can sit next to a made-up detail. This eval asks an LLM judge to split each answer into claims and check each one against the extracts it cites. The judge's prompt is `prompts/grounding_judge.txt` (placeholders `$question`, `$extracts` and `$answer`), and `GroundingOutput` is the shape it returns.

1. `check_grounding(llm, question, answer)` raises `ValueError` for a not-found answer, without calling the API.
2. `extracts` holds only the cited extracts, in the order of `answer.citations`: each one as `[<chunk id>]`, a newline and the chunk's text from `answer.hits`, separated by blank lines.
3. Call `messages.parse` with the judge model, `max_tokens=1024`, `output_format=GroundingOutput` and one user message rendered from `grounding_judge`. No system prompt. Record usage.
4. Return a `GroundingVerdict`: `supported` is true when every claim is supported, and `unsupported` lists the claims that aren't, in order.
5. Never raise on bad judge output. Return `supported=False` with `error="invalid_output"` when `parse` raises `ValidationError`, `error="stop_reason=<stop_reason>"` when `stop_reason` isn't `end_turn`, and `error="no_claims"` when the judge returns no claims.
6. `evaluate_grounding(llm, index, cases, k=3, min_score=0.3)` calls `answer_policy_question(llm, index, case.question, k=k, min_score=min_score)` for each case, then `check_grounding` for each answer that isn't not-found. Each case gives a `GroundingResult` with the status `not_found`, `supported`, `unsupported` (with the unsupported claims) or `error`. The tests replace both functions in this module, so call them by those names.
7. `build_grounding_report(results)` returns a dict with `cases`, `answered` (everything not not-found), `not_found`, `judged` (supported plus unsupported), `supported`, `errors`, `support_rate` (`supported / judged`, or `0.0` when nothing was judged) and `unsupported_ids`. An empty list raises `ValueError`.
8. `format_grounding_report(report)` returns three lines, with `Unsupported: none` when there are none:

   ```
   Answered: 3 of 4  Not found: 1
   Supported: 1 of 2 (50.0%)  Judge errors: 1
   Unsupported: r3
   ```

9. `python -m triage.evals.grounding --limit 6` answers the first 6 questions from `data/retrieval_cases.jsonl` with the keyword index (`--k`, default 3; `--min-score`, default 0.1), prints the report, then `Tokens: <in> in, <out> out over <calls> calls`. It creates the client with `LLMClient()`, because the test replaces `LLMClient` in this module.
