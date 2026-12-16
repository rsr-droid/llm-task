# Tasks: Claude Agent SDK

The interview email says you'll get a codebase with a skeleton and a set of tasks on LLMs and agents in Python, using the Claude SDK, in a hosted VS Code with a Claude Code terminal. A Glassdoor review says the round is building an agent and a subagent for a defined problem. This branch practises exactly that: one use case, every model call through the Claude Agent SDK (`claude-agent-sdk`), and tasks in build order.

## Background

Northgate Bank (made up) receives customer messages by email and chat. This repository is the start of a service that triages each message, lets a support agent look things up with tools, hands investigations to specialist subagents, escalates risky cases to a person, and measures itself with evals.

Some of the code already works: the bank data and escalation log (`bank.py`), the tool registry and the bank's tools (`tools.py`), prompt templates (`prompts.py` and `prompts/`), the data models (`models.py`) and `runner.py`. The tasks add everything that uses Claude.

**`runner.run` is the one place the code talks to the SDK.** Call `await runner.run(prompt, options)` (with `from triage import runner`) instead of calling `query()` yourself. It returns every message from the run. The unit tests replace it with a fake that plays back ready-made messages and records the options you sent, so they need no API key. `tests/fake_sdk.py` has the fake and helpers that build messages (`text`, `tool_call` and `result`).

There are more tasks than fit in an hour, as in the real interview. Pick an order and say why. Each task says what it builds on. Run one task's tests with, for example, `pytest tests/unit/test_task04_triage.py`.

For every task:

- All existing tests must keep passing.
- Add or extend tests where a requirement isn't covered.
- Run `isort .`, `black .` and `flake8 .` and fix anything they report.
- Log messages exactly as written here, including punctuation.
- When a task is done, run its live test against the real model, if it has one (see the README).
- Check SDK names against the installed package or the [Agent SDK Python reference](https://code.claude.com/docs/en/agent-sdk/python), not memory.

## Part 1: An agent on the Agent SDK

### Task 0 (warm-up, optional): A basic agent from the docs

File: `src/triage/warmup.py`. Tests: `test_task00_warmup.py`. Builds on: nothing. Follow the [quickstart](https://code.claude.com/docs/en/agent-sdk/quickstart) and the [custom tools guide](https://code.claude.com/docs/en/agent-sdk/custom-tools).

Before the bank's agent, build the smallest useful agent the docs describe: one tool you write yourself, served in-process, and locked-down options. `BRANCH_HOURS` and `WARMUP_SYSTEM` are given.

1. `make_opening_hours_tool()` returns a tool made with `@tool`: name `get_opening_hours`, a description that says when to use it (it must mention opening), and input schema `{"branch": str}`.
2. Its handler looks the branch up in `BRANCH_HOURS`, ignoring case and surrounding spaces, and returns `{"content": [{"type": "text", "text": "<Branch>: <hours>"}]}` with the branch name in title case.
3. An unknown branch returns the text `Unknown branch: <branch>. Known branches: Edinburgh, London, Manchester` (sorted, title case) with `"is_error": True`, instead of raising.
4. `warmup_options(settings)` serves the tool from an MCP server named `branches`, allows only `mcp__branches__get_opening_hours`, and sets `tools=[]`, `permission_mode="dontAsk"`, `setting_sources=[]`, `max_turns=3`, `system_prompt=WARMUP_SYSTEM` and `model=settings.model`.
5. `ask(question, settings)` runs the agent through `runner.run` and returns the last `ResultMessage`'s `result`. With no result, an error result or no text, raise `RuntimeError("The agent run failed")`.

### Task 1: Run a query and summarise what happened

File: `src/triage/agent.py`. Tests: `test_task01_run_and_summarise.py`. Builds on: nothing; you can start here.

A run yields `AssistantMessage`s (text and tool calls) and ends with a `ResultMessage` (the final text, turns, cost and whether it failed).

1. `summarise_run(messages)` returns a `RunSummary`:
   - `text`: the `ResultMessage`'s `result`; if that's `None`, the main agent's last text (ignore messages from inside subagents, which have `parent_tool_use_id` set);
   - `num_turns`, `total_cost_usd` and `is_error` from the last `ResultMessage`;
   - `tool_calls`: the name of every `ToolUseBlock`, in order, including those inside subagents.
2. With no `ResultMessage`, the run failed: `is_error=True`, `num_turns=0`, `total_cost_usd=None`, and `text` is the last text seen.
3. `run_agent(prompt, options)` calls `runner.run(prompt, options)` and returns `summarise_run` of the messages.

### Task 2: Serve the bank's tools to the agent

File: `src/triage/sdk_tools.py`. Tests: `test_task02_sdk_tools.py`. Builds on: nothing. Read the [custom tools guide](https://code.claude.com/docs/en/agent-sdk/custom-tools).

The bank's tools live in a `ToolRegistry`. The SDK serves them to Claude from an in-process MCP server.

1. `sdk_tool_name(name)` returns the name Claude sees: `mcp__bank__<name>`.
2. `build_sdk_tools(registry)` returns one SDK tool per registry tool, in `registry.names()` order, each made with `@tool(name, description, input_schema)` from the registry tool. The `_wrap(tool)` helper wraps one.
3. A tool's handler is `async` and takes the arguments dict. On success it returns `{"content": [{"type": "text", "text": json.dumps(result)}]}`.
4. Any exception (an unknown account, wrong arguments) returns the error message as the text, with `"is_error": True`, instead of raising.

### Task 3: Lock the agent down for a headless service

File: `src/triage/options.py`. Tests: `test_task03_options.py`. Builds on: Task 2. Read the `ClaudeAgentOptions` section of the Python reference.

Nobody is there to approve anything, and the agent must only touch the bank's tools.

1. `build_options(registry, settings, audit_log=None, prompt_name="agent_system")` returns `ClaudeAgentOptions` with:
   - `mcp_servers={"bank": create_sdk_mcp_server(name="bank", tools=build_sdk_tools(registry))}`;
   - `tools=[]`, so none of Claude Code's built-in tools;
   - `allowed_tools`: the SDK name of every registry tool, in order;
   - `permission_mode="dontAsk"`, so a call that would need approval is denied, not asked about;
   - `setting_sources=[]`, so settings files and CLAUDE.md on the machine are ignored;
   - `max_turns=MAX_TURNS` and `max_budget_usd=MAX_BUDGET_USD`;
   - `system_prompt=render_prompt(prompt_name)` and `model=settings.model`.
2. Leave `audit_log` unused for now; Task 6 wires it in.

### Task 4: Triage with structured output

File: `src/triage/classify.py`. Tests: `test_task04_triage.py`. Builds on: Task 1's idea of reading the result. Read [Get structured output from agents](https://code.claude.com/docs/en/agent-sdk/structured-outputs).

Turn a free-text message into a `TriageOutput` (category, urgency, account ID, summary, whether to escalate). Bad output must never crash the service: it goes to a person instead.

1. `read_structured(messages, model)` returns `(validated_object, None)`, or `(None, reason)`. Use the last `ResultMessage` and check in this order:
   - no `ResultMessage`: `"no_result"`;
   - `subtype` `error_max_structured_output_retries`: that subtype;
   - `is_error`: `"is_error"`;
   - no `structured_output`: `"missing_output"`;
   - `model.model_validate` raises `ValidationError`: `"invalid_output"`.
2. `triage_options(settings, prompt_name="triage_system_v1")`: no tools (`tools=[]`, `allowed_tools=[]`), `permission_mode="dontAsk"`, `setting_sources=[]`, `max_turns=3`, `system_prompt=render_prompt(prompt_name)`, `model=settings.model` and `output_format={"type": "json_schema", "schema": TriageOutput.model_json_schema()}`.
3. `triage(message_id, message, settings, prompt_name="triage_system_v1")` sends the message through `runner.run` and returns a `TriageResult`: `status="triaged"` with the output's fields, or `status="needs_review"` with `review_reason` set to the reason from requirement 1.

### Task 5: Rules in code around the agent

File: `src/triage/pipeline.py`. Tests: `test_task05_rules.py`. Builds on: Tasks 1, 3 and 4.

The model can't be trusted to escalate every risky case, so the rules run in code after the agent.

1. `handle_message(message_id, message, registry, escalations, settings, audit_log=None)` triages first (Task 4). "The account" is the result's `account_id`, or `"UNKNOWN"`.
2. If triage says `needs_review`, don't run the agent: add an escalation for the account with reason `Needs human review: <review_reason>` and priority `medium`, and return.
3. Otherwise run the agent (Task 1) with `build_options(registry, settings, audit_log)` and this prompt: the message, a blank line, then `Triage: category=<category>, urgency=<urgency>`.
4. Afterwards, if the category is `fraud` or `needs_escalation` is true, and `escalations.for_account(account)` is empty, escalate. Fraud: reason `Automatic: suspected fraud`, priority `high`. Otherwise: reason `Automatic: flagged for escalation by triage`, priority the triage urgency. The agent's own `escalate_to_human` calls write to the same log, so an account is never escalated twice.
5. Log every automatic escalation at INFO level as `Auto-escalated <account_id>: <reason>`.
6. Return a `HandleResult`: the triage result, the agent's `RunSummary` (`None` if it didn't run) and `auto_escalated`.

## Part 2: Controlling the agent

### Task 6: Hooks

File: `src/triage/hooks.py`, and `build_options` in `options.py`. Tests: `test_task06_hooks.py`. Builds on: Task 3. Read the [hooks guide](https://code.claude.com/docs/en/agent-sdk/hooks).

1. `require_escalation_reason` is a PreToolUse hook. If `tool_input["reason"]` is missing, isn't text, or is shorter than 10 characters once stripped, deny it: return `hookSpecificOutput` with `hookEventName` `PreToolUse`, `permissionDecision` `deny` and the `permissionDecisionReason` `Escalations need a specific reason of at least 10 characters.` Otherwise return `{}`.
2. `make_audit_hook(audit_log)` returns a PostToolUse hook that appends `{"tool": <tool_name>, "input": <tool_input>}` and returns `{}`.
3. `build_hooks(audit_log)` returns the PreToolUse hook for `escalate_to_human` only (by its SDK name) and the audit hook for every tool.
4. In `build_options`, set `hooks=build_hooks(audit_log)`, with an empty list when `audit_log` is `None`.

### Task 7: Approve, deny or change tool calls

File: `src/triage/permissions.py`. Tests: `test_task07_permissions.py`. Builds on: Task 3. Read [Configure permissions](https://code.claude.com/docs/en/agent-sdk/permissions), especially which calls never reach `can_use_tool`.

1. `make_permission_check(customer_account, decisions=None)` returns an async `can_use_tool` callback taking `(tool_name, input_data, context)`.
2. A call whose `account_id` isn't the customer's is denied: `PermissionResultDeny(message="You can only use tools on the customer's own account, <customer_account>.")`.
3. A `get_recent_transactions` call (by its SDK name) asking for more than 20 transactions is allowed with `updated_input` that caps `limit` at 20.
4. Anything else is allowed unchanged: `PermissionResultAllow(updated_input=input_data)`.
5. Every call appends `{"tool": tool_name, "decision": ...}` to `decisions`: `"deny"`, `"allow_changed"` or `"allow"`.
6. `build_guarded_options(registry, settings, customer_account, decisions=None)` starts from Task 3's options and makes sure the callback runs: remove the four tools in `GATED_TOOLS` from `allowed_tools`, set `permission_mode="default"` and set `can_use_tool`. A call that `allowed_tools` approves, or that `dontAsk` denies, never reaches the callback.

### Task 8: A multi-turn conversation

File: `src/triage/chat.py`. Tests: `test_task08_chat.py`. Builds on: Tasks 1 and 3. Read the `ClaudeSDKClient` section of the Python reference, including how it differs from `query()`.

`query()` starts a new session every time. `ClaudeSDKClient` keeps one open, so "how do I unfreeze it?" continues the conversation. This task uses the client directly, not `runner.run`.

1. `SdkChat(registry, settings, client=None)` stores `build_options(registry, settings)` as `self.options` and, with no client given, creates `ClaudeSDKClient(options=self.options)`; the tests pass a fake. `self.turns` starts empty.
2. As an async context manager it connects the client on entry and disconnects on exit.
3. `send(text, timeout=120.0)` sends the text with the client's `query`, collects every message from `receive_response()`, appends `summarise_run(messages)` to `self.turns` and returns it.
4. A blank `text` raises `ValueError("Message must not be empty")` without sending anything.
5. If the reply takes longer than `timeout` seconds, call `interrupt()` and raise `TimeoutError("No reply within <timeout> seconds")`. Nothing is added to `self.turns`.
6. Leave the `options` and `summarise` parameters for Task 9c: use `build_options` and Task 1's `summarise_run` for now.

## Part 3: Subagents

### Task 9: Subagents

File: `src/triage/subagents.py`. Tests: `test_task09_subagents.py`. Builds on: Tasks 1, 3 and 6. Read [Subagents in the SDK](https://code.claude.com/docs/en/agent-sdk/subagents).

`SUBAGENTS` defines two specialists: a fraud investigator and a card specialist. The main agent starts them with its `Agent` tool; each runs in a fresh context and only its final report comes back.

1. `build_agent_definitions(specs=None)` returns one `AgentDefinition` per spec (`SUBAGENTS` by default), keyed by name, in order: the spec's `description`, `prompt=render_prompt(spec.prompt_name)`, `tools` as the SDK names of the spec's tools, `model="haiku"` and `maxTurns=spec.max_turns`.
2. `make_subagent_stop_hook(subagent_log)` returns a SubagentStop hook that appends `{"agent": <agent_type>, "report": <last_assistant_message>}` and returns `{}`.
3. `build_orchestrator_options(registry, settings, audit_log=None, subagent_log=None, prompt_name="orchestrator_system")` starts from `build_options(..., prompt_name=prompt_name)` and changes:
   - `tools` to `["Agent"]`, and adds `"Agent"` to the end of `allowed_tools`;
   - `agents` to `build_agent_definitions()`;
   - `env` to include `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH="1"`, so subagents can't start their own;
   - `hooks`: keep Task 6's and add a `SubagentStop` entry with the hook from requirement 2.
4. `summarise_orchestrator_run(messages)` returns Task 1's fields plus `delegations` (the `subagent_type` of each main-agent `Agent` call; older SDK versions call the tool `Task`, so accept both) and `subagent_tool_calls` (tool names from messages with `parent_tool_use_id` set).
5. `run_orchestrator(prompt, registry, settings, audit_log=None, subagent_log=None)` runs it through `runner.run` and returns the summary.

### Task 9b (optional): Add a subagent of your own

Files: `src/triage/subagents.py`, `src/triage/prompts/`. Tests: `test_task09b_add_subagent.py`. Builds on: Task 9.

Customers also dispute payments they did make: a duplicate charge, a wrong amount, a fee, a refund that hasn't arrived. That's a different job from fraud, so give it its own specialist.

1. Add a `SubagentSpec` named `disputes-specialist` to the end of `SUBAGENTS`, with tools `lookup_account` and `get_recent_transactions` and `max_turns=3`.
2. Its description tells the main agent when to use it, and when not: payments the customer says they didn't make go to the fraud investigator.
3. Write its prompt in `prompts/subagent_disputes_specialist.txt`, at least 30 words, and point the spec's `prompt_name` at it. Model it on the fraud investigator's: who it reports to, what to check, what to report, and what it can't do.
4. Update `orchestrator_system.txt` so the main agent knows disputes can be delegated.
5. Run the live test and check it delegates a disputed fee to the new specialist, not the fraud investigator.

### Task 9c (optional): A conversation that can use subagents

File: `src/triage/chat.py`. Tests: `test_task09c_chat_with_subagents.py`. Builds on: Tasks 8 and 9.

Task 8's chat has tools but no subagents, and Task 9's orchestrator answers one message at a time. Combine them, so any turn of a conversation can hand work to a specialist.

1. `SdkChat` uses the `options` it's given, if any, instead of `build_options`.
2. Each turn's messages go through the `summarise` function it's given (Task 1's `summarise_run` by default).
3. `orchestrator_chat(registry, settings, audit_log=None, subagent_log=None, client=None)` returns an `SdkChat` with Task 9's orchestrator options and `summarise_orchestrator_run`, so each turn reports its `delegations` and `subagent_tool_calls`.

### Task 10: Structured output from an agent that uses tools

File: `src/triage/assessment.py`. Tests: `test_task10_assessment.py`. Builds on: Tasks 4 and 9.

The agent can use its tools and subagents first, and still finish with a validated `CaseAssessment`.

1. `build_assessment_options(registry, settings)` is Task 9's orchestrator options with `output_format` built from `CaseAssessment`.
2. `read_assessment(messages)` returns an `AssessmentRun`: the assessment and error from Task 4's `read_structured`, and `tool_calls`: every `ToolUseBlock` name, in order, except `StructuredOutput`, the tool the SDK adds to deliver the answer.
3. `assess_case(prompt, registry, settings)` runs it through `runner.run`.

### Task 11 (optional): Debug an Agent SDK agent

File: `src/triage/debug_agent.py`. Tests: `test_task11_debug_agent.py`. Builds on: Tasks 1, 2 and 9.

A colleague's agent: read-only tools run freely, escalations go through a permission check and a hook, and fraud goes to the investigator. Nothing raises an error, but the team reports:

> "Claude says it can't access the account tools. It never hands fraud to the investigator. Our escalation check never runs, and once we got escalations working, a one-word reason still went through, and an escalation with no reason crashed the hook. Answers sometimes stop at 'Let me check your account', and the cost always shows as zero."

Some symptoms only show once others are fixed.

1. Find and fix every cause; there are at least six. For each, explain the bug out loud before you fix it: the symptom, the line, and why.
2. Before you fix each bug, write a test that fails because of it.
3. Keep the colleague's design: read-only tools auto-approved, escalations checked by `check_escalation` and `block_vague_escalations`, and fraud delegated to the investigator.

## Part 4: Evals

### Task 12: Evaluate what the agent did

File: `src/triage/evals/trajectory.py`. Tests: `test_task12_trajectory.py`. Builds on: Task 9 for `main`; the tests use ready-made messages.

A good reply isn't enough: did the agent delegate, call the right tools and escalate when it should? `data/trajectory_cases.jsonl` holds six labelled cases.

1. `summarise_trajectory(messages)` returns a `Trajectory` from every `ToolUseBlock`, main agent and subagents alike, skipping `StructuredOutput`:
   - `tool_calls`: short names, in order (`short_name` turns `mcp__bank__lookup_account` into `lookup_account`);
   - `delegations`: the `subagent_type` of each `Agent` or `Task` call;
   - `escalations`: the `account_id` of each `escalate_to_human` call;
   - `is_error`, `num_turns` and `total_cost_usd` from the last `ResultMessage` (with none: `True`, `0`, `None`);
   - `reply`: the `ResultMessage`'s `result`, or the main agent's last text.
2. `check_trajectory(case, trajectory)` returns the problems in this order: `run failed`; `did not escalate` or `escalated unexpectedly`; `did not delegate to <agent>` when `expect_delegation` is set; `never called <tool>` for each missing `must_use` tool; `called <tool>` for each `must_not_use` tool used. Empty means it passed.
3. `evaluate_trajectories(cases, run_case, runs=1, judge=None)` is async. For each case it awaits `run_case(case.message)` `runs` times and returns a `CaseSummary`: runs passed, and how often each problem came up. `runs` below 1 raises `ValueError`. (`judge` is for Task 13.)
4. `format_trajectory_report(summaries)` returns one line per case (its problems with their counts, in the order they first came up), then a totals line:

   ```
   t01: 3/3
   t02: 1/3  did not escalate (2), run failed (1)
   Cases passing every run: 1 of 2  Runs passing: 4 of 6
   ```

5. `python -m triage.evals.trajectory --runs 3` runs every case through Task 9's orchestrator with `runner.run`, a fresh registry for each run, and prints the report.

### Task 13: An LLM judge on the Agent SDK

Files: `src/triage/evals/judge.py`, `src/triage/evals/trajectory.py`. Tests: `test_task13_judge.py`. Builds on: Tasks 4 and 12.

Some outputs can't be checked with `==`. The judge is itself an Agent SDK call: structured output and no tools.

1. `judge_options(settings)`: `tools=[]`, `allowed_tools=[]`, `permission_mode="dontAsk"`, `setting_sources=[]`, `max_turns=3`, `model=settings.judge_model` and `output_format` built from `JudgeOutput`.
2. `judge_reply(message, reply, settings)` sends `render_prompt("judge_rubric", message=message, reply=reply)` through `runner.run` and returns a `JudgeVerdict` from the output. If `read_structured` gives a reason, return `JudgeVerdict(passed=False, score=0, reasons="", error=<reason>)` instead of raising.
3. In `evaluate_trajectories`, when a `judge` is given, grade each run's reply with `await judge(case.message, reply)`. An empty reply counts as checked and failed, without calling the judge; a verdict with an `error` counts as a judge error, not a fail. Track `replies_checked`, `replies_passed` and `judge_errors`.
4. When a case had replies judged or judge errors, its line adds `replies <passed>/<checked>` (and `, judge errors <n>` if any) before its problems, and, if any case did, the totals line ends with `  Replies passing: <passed> of <checked>`.
5. `--judge` turns this on from the command line, with `judge_reply` and `Settings.from_env()`.

### Task 14: Calibrate the judge against human labels

File: `src/triage/evals/calibration.py`. Tests: `test_task14_calibration.py`. Builds on: Task 13 for `calibrate` (its unit test replaces the judge).

1. `agreement(a, b)` is the share of positions where two lists of pass/fail labels match. Lists of different lengths, or empty lists, raise `ValueError`: put that check in the `_check_pair(a, b)` helper.
2. `cohens_kappa(a, b)` is Cohen's kappa for two raters. When chance agreement is 1 (both raters gave one label throughout), return `1.0`.
3. `calibrate(labels, settings)` is async: judge every labelled reply with `judge_reply(label.message, label.reply, settings)`. Leave judge errors out of the numbers and list their IDs in `errors`. Return a `CalibrationReport` with the count, agreement, kappa and the IDs where the judge and the human disagree.
4. `python -m triage.evals.calibration` prints:

   ```
   Labels: 12  Agreement: 91.7%  Kappa: 0.83
   Disagreements: h03
   Judge errors: none
   ```

### Task 15: Compare two system prompts

File: `src/triage/evals/compare.py`. Tests: `test_task15_compare.py`. Builds on: Tasks 9 and 12.

Is `orchestrator_system_v2` worse than the current prompt? Decide with data.

1. `make_run_case(settings, prompt_name)` returns an async `run_case(message)` for Task 12 that runs the orchestrator through `runner.run` with that system prompt and a fresh registry each time.
2. `pass_rate(summaries)` is the share of all runs, across every case, that passed. No runs raises `ValueError`.
3. `compare_prompts(cases, baseline, candidate, settings, runs=3)` returns the two pass rates, baseline first, on the same cases.
4. `is_regression(baseline_rate, candidate_rate, threshold=0.1)` is true when the candidate is more than `threshold` below the baseline.
5. `format_comparison(baseline, baseline_rate, candidate, candidate_rate, threshold)` returns:

   ```
   v1: 90.0% of runs passing
   v2: 50.0% of runs passing
   REGRESSION: v2 is 40.0 points below v1
   ```

   or `No regression` as the last line.
6. `python -m triage.evals.compare --runs 3` prints the comparison and exits with 1 on a regression, otherwise 0.

## Part 5: Retrieval (extras)

General guides to AI engineer interviews list retrieval often, and Indicium's listings mention vector stores and context retrieval. Anthropic doesn't offer an embedding model, and its docs point to Voyage AI, so Tasks 16 to 19 use the `voyageai` package. The unit tests don't need a Voyage key; see the README for running the live tests.

### Task 16: Embeddings with a cache

File: `src/triage/embeddings.py`. Tests: `test_task16_embeddings.py`. Builds on: nothing.

Read the [Voyage embeddings docs](https://docs.voyageai.com/docs/embeddings) first, especially `input_type`. Only `VoyageEmbedder` is specific to Voyage. Everything else works through the `Embedder` protocol (texts in, one vector per text out), so changing provider means writing one new wrapper.

1. `VoyageEmbedder.embed(texts, input_type)` calls `self.client.embed(batch, model=self.model, input_type=input_type)` and returns one vector per text, in order.
2. Send at most `batch_size` texts per request. An empty list makes no request.
3. Count requests in `self.calls` and add each result's `total_tokens` to `self.total_tokens`.
4. `input_type` must be `"document"` or `"query"`; anything else raises `ValueError`.
5. `CachedEmbedder.key(text, input_type)` is the SHA-256 hex digest of `<model>`, a newline, `<input_type>`, a newline and the text, where `<model>` is the inner embedder's `model` attribute or `""` if it has none.
6. `CachedEmbedder.embed` sends only texts that aren't cached, in one call to the inner embedder, and sends each distinct text once even if it appears twice. It returns vectors for all the texts, in order.
7. Count `self.hits` and `self.misses`: a text found in the cache, or repeated within the same call, is a hit; each text sent to the inner embedder is a miss.
8. With a `cache_path`, save the cache as JSON after every call that embedded something, creating the folder if needed, and load it in `__init__`.

### Task 17: Chunking and vector search

File: `src/triage/search.py`. Tests: `test_task17_search.py`. Builds on: Task 16 for real embeddings; the tests use a fake embedder.

`load_policies`, `chunk_all` and `KeywordIndex` (a TF-IDF baseline) already work.

1. `chunk_policy(policy_id, text, max_chars=500)` splits the text into paragraphs at blank lines and collapses the whitespace inside each paragraph to single spaces.
2. A paragraph longer than `max_chars` is split at sentence ends (`.`, `!` or `?` followed by whitespace) and the sentences are packed into pieces of at most `max_chars`, joined by a single space. A single sentence longer than that stays whole.
3. Then merge neighbouring pieces, joined by a blank line, as long as the result is at most `max_chars`.
4. Chunk IDs are `<policy_id>#1`, `<policy_id>#2` and so on.
5. `VectorIndex.add(chunks)` embeds the chunk texts with `input_type="document"` and appends them. `search(query, k, min_score)` embeds the query with `input_type="query"`.
6. Rank by cosine similarity: normalise the vectors to unit length (the `_normalise(matrix)` helper, one vector per row), then take dot products. Don't assume the embedder normalises (the test one doesn't). A zero vector must not cause a division by zero: leave it as zeros.
7. Return at most `k` `Hit`s with a score of at least `min_score`, best first, with ties in the order the chunks were added. An empty index returns `[]`.

### Task 18: A policy agent with a search tool

File: `src/triage/policy_agent.py`. Tests: `test_task18_policy_agent.py`. Builds on: Tasks 1 and 2; any object with a `search` method works as the index, so `KeywordIndex` needs no Voyage key.

The agent searches the policies itself and answers with citations. Code then checks that every citation points at an extract the tool really returned.

1. `build_policy_tool(index, retrieved)` returns a registry `Tool` named `search_policies`, with a required string `query` and an optional integer `k` (default 3). It returns `{"results": [{"id", "policy", "text", "score"}, ...]}` with the score rounded to 3 places, and appends each chunk ID it returns to `retrieved`, once, in order.
2. A blank query raises `ToolError("query must not be empty")`, and a `k` outside 1 to 5 raises `ToolError("k must be between 1 and 5")`.
3. `policy_options(index, settings, retrieved)`: a registry with only that tool, served as in Task 3, with `allowed_tools` holding only its SDK name, `tools=[]`, `permission_mode="dontAsk"`, `setting_sources=[]`, `max_turns=4` and the `policy_qa_system` prompt.
4. `answer_policy_question(question, index, settings, retrieved=None)` runs the agent (Task 1). If the reply is exactly `NOT_FOUND`, return it as it is.
5. Otherwise keep the citations (`CITATION` matches `[card-freezing#2]`) that are in `retrieved`, in order of first appearance, without repeats. If none is left, log the warning `Uncited answer replaced with not-found` and return `NOT_FOUND`. Return a `PolicyAnswer` with the text, the kept citations and `retrieved`.

### Task 19: Evaluate retrieval

File: `src/triage/evals/retrieval.py`. Tests: `test_task19_retrieval_eval.py`. Builds on: Task 17 for the vector index; the tests use a stub index.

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
