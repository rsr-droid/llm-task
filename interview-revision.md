# Interview revision: questions and answers

These are the questions from the mock interview, in task order. Each one has:
- **You said**: a short version of your answer. ✅ means right, 🟡 means partly right, ❌ means wrong or skipped.
- **Answer**: what to say in the interview.
- **One-liner**, where there is one: a sentence you can say out loud.

Cover up the answer and try each question first.

---

## Task 0: Warm-up ([warmup.py](src/triage/warmup.py))

### Q1. Why does `get_opening_hours` return `is_error: True` for an unknown branch, instead of raising? What does the model do next?
**You said** ✅: It lets Claude handle the error and recover, for example by asking the customer for more details.

**Answer:** The model reads the error and recovers. For example, it asks which branch the customer meant.

### Q1a. If the handler did `raise ValueError(...)` instead, what happens to the run? What does returning the error yourself still get you?
**You said** ❌: The run ends.

**Answer:** **The run doesn't end.** `create_sdk_mcp_server` catches any exception in a tool and turns it into an error result containing `str(e)`. The model still gets an error and carries on. Returning the error yourself still gets you two things:
- **You choose what the model reads.** "Known branches: Edinburgh, London, Manchester" tells it how to recover. A raised exception only gives it `str(e)`.
- **It shows this is expected, not a bug.** An unknown branch is ordinary input. Save exceptions for real failures, because their text can expose internals.

### Q1b. What do `tools=[]`, `allowed_tools=["mcp__branches__get_opening_hours"]` and `permission_mode="dontAsk"` each do?
**You said** 🟡: (1) ✅ turns off the built-in tools. (2) 🟡 the full tool name is needed. (3) ❌ "dontAsk lets the agent run tools without asking".

**Answer:**
1. `tools=[]`: no built-in Claude Code tools (Bash, web search and so on).
2. `allowed_tools`: the tools Claude may use **without a permission check**. It's a list of tools, not a server.
3. `dontAsk`: **it doesn't approve anything.** It means "never ask anyone". Any tool **not** in `allowed_tools` is refused straight away. `allowed_tools` approves; `dontAsk` turns down everything else.

### Q1c. What if you'd written `allowed_tools=["get_opening_hours"]`? Does anything crash, and how would you find out?
**You said** ❌: It would crash because the name format is wrong.

**Answer:** **Nothing crashes.** The bare name doesn't match the real name, `mcp__branches__get_opening_hours`, so the tool isn't pre-approved. `dontAsk` refuses it, and Claude replies "Sorry, I can't check opening hours." The run finishes with `is_error=False`.

How you'd catch it:
- After a run: `ResultMessage.permission_denials` isn't empty.
- Before a run: a unit test that checks the exact names in `allowed_tools`.
- With the real model: a live test that checks the tool was called and the reply contains the hours.

**One-liner:** "With the Agent SDK, a wrong setting usually doesn't throw an error. It quietly makes the agent worse, so I test what the agent did, not just whether it crashed."

---

## Task 1: Running the agent ([agent.py](src/triage/agent.py))

### Q2. What does `ResultMessage` tell you that the assistant messages don't? Why is a run with no `ResultMessage` treated as a failure?
**You said** ❌: ResultMessage is a tool's output.

**Answer:** `ResultMessage` is **not** a tool's output. Tool outputs come back in a `UserMessage` as a `ToolResultBlock`. `ResultMessage` is the **last message of the whole run**, like a receipt:
- `result`: Claude's final answer
- `is_error` and `subtype`: did it work, and if not, why (e.g. `error_max_turns`)
- `num_turns`, `total_cost_usd`, `usage`, `duration_ms`
- `session_id`, `permission_denials`, `structured_output`

**No `ResultMessage` means the run never finished.** It crashed, was killed, timed out or the connection dropped. You can't tell if it worked, so you assume it failed. Counting an unknown run as a success is how half-finished answers reach customers.

Side note: the code checks `result is None`, so an empty string `""` wouldn't use the `last_text` fallback.

### Q2a. `summarise_run` only takes text when `not message.parent_tool_use_id`. What does that filter out?
**You said** ✅: Subagent messages.

**Answer:** It filters out **subagent messages**. `last_text` is **replaced** by each new message's text, not added to. Without the check, a subagent's internal report ("Transactions 3 and 7 look unauthorised…") could become the reply to the customer.

### Q2b. `tool_calls` collects every tool call, including ones made inside subagents. When would mixing them cause a problem?
**You said** 🟡 (after a hint): It's useful for checking which agent called which tool.

**Answer:** From one mixed list, **you can't tell who made a call.** "The subagent looked at the transactions" and "the main agent looked at them itself" produce the same list. That doesn't matter in Task 1, because there are no subagents yet. It matters from Task 9 on.

**One-liner:** "It's fine for one agent. Once there are subagents, I'd split the list by `parent_tool_use_id`."

---

## Task 2: Tools ([sdk_tools.py:20-35](src/triage/sdk_tools.py#L20-L35))

### Q3. When Claude calls `lookup_account`, how does that handler know to run `lookup_account`'s function and not another tool's?
**You said** 🟡: The decorator registers `source.name`, and the handler uses that tool's function.

**Answer:** Two parts:
1. `@tool(source.name, ...)` registers the handler under that name, so the SDK runs the right **handler**.
2. Each call to `_wrap` gets **its own `source`**, and the handler remembers it. This is a **closure**. So each handler runs its own **function**.

### Q3a. (Hypothetical, not your code) If you dropped `_wrap` and defined the handler straight inside a `for` loop, whose function runs when Claude calls `lookup_account`?
**You said** ❌: Not sure.

**Answer:** **The last tool's function, every time.** There's only one `source` variable in the loop, and each pass overwrites it. The handler looks `source` up when it **runs**, not when it's **defined**. Claude calls tools after the loop has finished, when `source` holds the last tool. The tool **names** still look right, because `@tool(source.name, ...)` reads the name during the loop. So nothing crashes; you just get the wrong data back.

```python
fs = []
for i in ["lookup_account", "get_card_status", "get_recent_transactions"]:
    def h(): return i
    fs.append(h)
print([f() for f in fs])
# ['get_recent_transactions', 'get_recent_transactions', 'get_recent_transactions']
```

It has nothing to do with `async`. A plain `def` does the same thing.

**One-liner:** "A function looks the variable up when it's called, not when it's defined. `_wrap` gives each handler its own copy."

---

## Task 3: Options ([options.py:15-16, 32-33](src/triage/options.py#L15-L33))

### Q4. What do `max_turns=8` and `max_budget_usd=0.50` each protect you from? How would you pick the numbers?
**You said** ✅: Stopping endless calls and overspending. Pick numbers based on what the task needs and the model's price.

**Answer:**
- `max_turns` stops **loops**: the agent calling tools over and over without finishing.
- `max_budget_usd` stops **runaway cost**, which can happen in only a few turns. Every turn re-reads the whole conversation, so one huge tool result (5,000 transactions) makes every later turn expensive. `max_turns` wouldn't catch that.
- **Pick the numbers from data.** Run realistic cases, see how many turns and how much money normal successful runs use, and set the limits comfortably above that. Measure again when you change model.

### Q4a. A run hits the 8-turn limit before it's finished. What does your code get back, and what should happen to the customer's message?
**You said** 🟡: A `stop_reason` for max_turns, and send the user a message explaining what happened.

**Answer:**
- Check **`subtype`**, not `stop_reason`. You get `is_error=True` and `subtype="error_max_turns"` (or `"error_max_budget_usd"`).
- **Don't send the half-finished text.** It might be wrong.
- **Pass the message to a person**, and tell the customer "we're looking into it".
- **Log it.** Lots of runs hitting the limit means the prompt or tools have a problem, or the limit is too low.

**One-liner:** "When the agent can't finish, fall back to a person, not a guess."

---

## Task 4: Structured output ([classify.py:19-34](src/triage/classify.py#L19-L34))

### Q5. The SDK already makes the output match your JSON schema. Why still run `model_validate` on line 32?
**You said** 🟡: model_validate checks the data types, while the SDK only checks for None.

**Answer:** The `None` check is **your** code. The SDK **does** check the structure, and asks the model to retry if it doesn't match (if retries run out you get `error_max_structured_output_retries`). You still validate because:
1. **You get a real Python object**: `structured_output` is a plain dict; `model_validate` turns it into a typed `TriageOutput`.
2. **Pydantic can check more than JSON schema**, such as a custom rule like "`account_id` must start with `ACC-`".
3. **It's a safety net** against SDK changes. A failure becomes `"invalid_output"` and goes to review instead of crashing.

### Q5a. When the output is bad, why send it to review instead of retrying?
**You said** 🟡: To save tokens and keep classification quick.

**Answer:**
1. **The SDK has already retried.** Bad output usually comes from the message itself, so another retry fails the same way and costs more.
2. **Nothing gets lost.** A person picks it up. A fraud report stuck in a retry loop is worse.
3. **You learn from failures.** The review queue is a list of real cases that break your prompt.

**One-liner:** "The SDK already retried. More retries cost more and probably fail the same way, so I send it to a person, where it's safe and I can see what went wrong."

---

## Task 5: Pipeline ([pipeline.py:42-50](src/triage/pipeline.py#L42-L50))

### Q6. Why enforce "always escalate fraud" in code instead of in the prompt?
**You said** ✅: A prompt is a guideline; code is a hard rule that's repeatable.

**Answer:** A prompt is something the model **usually** follows; code runs **every time**. Also:
- **You can test it.** A unit test proves fraud is always escalated.
- **You can show it to an auditor.** "The rule is in this function" beats "we asked the model nicely."

### Q6a. `not escalations.for_account(account)` on line 43 stops double escalation. How does it know the agent already escalated?
**You said** 🟡: It searches the escalation log for that account.

**Answer:** It works because the agent's `escalate_to_human` tool writes to **the same log object** ([tools.py:72-77](src/triage/tools.py#L72-L77)). Two things must be true:
- The **same** `EscalationLog` is passed to `build_registry` and to `handle_message`.
- The check runs **after** the agent (line 41 before line 43).

---

## Task 6: Hooks ([hooks.py:12-26](src/triage/hooks.py#L12-L26))

### Q7. Why block an escalation with a reason under 10 characters, rather than letting it through or filling in a reason yourself? What does the agent do next?
**You said** 🟡: A short reason isn't useful, and a filled-in one would be generic ✅. "The hook logs the issue" ❌.

**Answer:** The agent is the only one with the details, so make it write them. After a deny:
1. The tool **never runs**.
2. The agent gets your `permissionDecisionReason` as the result.
3. It usually **tries again with a proper reason**.

The `PreToolUse` hook doesn't log anything. The audit hook is `PostToolUse`, which only fires **after a tool runs**, so blocked calls never reach the audit log.

| Tool call | Runs? | In the audit log? |
|---|---|---|
| `lookup_account` | Yes | Yes |
| `escalate_to_human`, good reason | Yes | Yes |
| `escalate_to_human`, short reason | No, blocked | **No** |

Returning `{}` from a hook means "no objection". It doesn't approve the call; the normal permission checks still run.

### Q7a. What does `matcher=sdk_tool_name("escalate_to_human")` do, and what if you removed it?
**You said** 🟡: It runs the hook only for that tool ✅. Without it the hook never runs ❌.

**Answer:** **Without a matcher, the hook runs before every tool.** `lookup_account` has no `reason`, so the check fails and **every tool call gets blocked**. The agent can't look anything up, and nothing crashes.

---

## Task 7: Permissions ([permissions.py:52-59](src/triage/permissions.py#L52-L59))

### Q8. Why remove the gated tools from `allowed_tools`? What if you left them in?
**You said** ✅: They'd skip the permission check.

**Answer:** Tools in `allowed_tools` are approved before `can_use_tool` is ever asked, so the check would be **skipped silently**. The agent could look up any customer's account, and nothing would raise an error.

### Q8a. Why change `permission_mode` from `"dontAsk"` to `"default"`? What would happen to `can_use_tool` with `"dontAsk"`?
**You said** 🟡: dontAsk denies anything not pre-approved ✅; "default turns off auto-approvals" ❌.

**Answer:** `"default"` doesn't turn off `allowed_tools`; those tools are still approved straight away. It only changes what happens to the **rest**: they go to `can_use_tool` instead of being refused. With `"dontAsk"`, the gated tools (no longer pre-approved) would be refused straight away and **`can_use_tool` would never run**. The agent couldn't even look up the customer's own account.

The two changes go together: take the tools out of `allowed_tools`, **and** switch to `"default"`.

### Q8b. When the agent asks for more than 20 transactions, why lower the limit to 20 instead of blocking? (lines 35-37)
**You said** ✅: So the customer still gets an answer, not just an error.

**Answer:** Also:
- **It saves a turn.** Blocking makes the agent ask again with a smaller number.
- **The response matches the risk.** Another customer's account is never OK, so block it. Too many transactions is a reasonable request that's too big, so shrink it.
- Trade-off: the agent isn't told the limit was lowered, so it may think it saw everything.

---

## Task 8: Chat ([chat.py:17-63](src/triage/chat.py#L17-L63))

### Q9. Why keep one `ClaudeSDKClient` open, instead of a separate `query()` per message?
**You said** ✅: `query()` handles one message; the client keeps the conversation going.

**Answer:** Say *what goes wrong*: turn 1 is "ACC-1002, why is my card frozen?", turn 2 is "How do I unfreeze it?". With separate `query()` calls, turn 2 starts from nothing and doesn't know the account or what "it" means. The client also lets you `interrupt()`. (`query()` can continue a conversation if you pass `resume=session_id`, but for live chat the client is the natural fit.)

### Q9a. On timeout, why call `client.interrupt()` before raising `TimeoutError`?
**You said** ❌: So the agent can read the timeout error and reply.

**Answer:** The `TimeoutError` goes to **your code**, not the agent. `asyncio.wait_for` only stops **your code waiting**. Claude runs in a **separate process** (the CLI) and keeps going. Without `interrupt()`:
- it keeps costing money,
- it can keep calling tools (even `escalate_to_human`),
- its late messages sit in the stream, and the **next** `send()` can pick up the old reply.

**One-liner:** "`wait_for` stops my waiting, `interrupt` stops Claude's work. I need both."

### Q9b. Why pass `summarise=summarise_orchestrator_run` into `SdkChat` instead of writing an `OrchestratorChat` class? (lines 66-76)
**You said** ✅: Otherwise you'd duplicate code.

**Answer:** Connecting, sending, the timeout, interrupt and turns are all the same. Only the options and the summary differ, so pass those in. With two classes, a bug fix (e.g. to the timeout) has to be made twice, and one day someone fixes only one.

---

## Task 9: Subagents ([subagents.py](src/triage/subagents.py))

### Q10. Each subagent's `description` ends with "Give it the account ID and…". Why? What can a subagent see? (lines 38-70)
**You said** 🟡: It can't see the main agent's system prompt ✅; it can see the conversation ❌.

**Answer:** A subagent starts **fresh**. It sees only:
1. its own `prompt` (system prompt, line 90), and
2. the task message the main agent writes when it calls the `Agent` tool.

It does **not** see the conversation. So the description tells the main agent what to put in the task.

| Field | Who reads it | What it's for |
|---|---|---|
| `description` | Main agent | When to delegate, and what to include |
| `prompt` | Subagent | How to do the job |

Bonus: the subagent's long investigation stays out of the main agent's context. Only its report comes back.

### Q10a. Why can't subagents escalate, or start their own subagents? (line 125 sets spawn depth to 1)
**You said** ✅: Avoids duplicate escalations, complexity, tracing difficulty and cost.

**Answer:** Also:
- **Only the main agent has the whole picture.** A subagent only sees its task, so it's worse placed to decide.
- **Fewer places to guard.** The escalation hook and the double-escalation check are built around the main agent.

### Q10b. How do lines 141 and 143 tell you (a) the main agent delegated, and (b) which calls happened inside a subagent?
**You said** 🟡: Mostly right, but said `parent_tool_case_id` and "the subagent's ID".

**Answer:**
- It's **`parent_tool_use_id`**. Its value is the ID of **the main agent's `Agent` tool call** that started the subagent, not a subagent ID.
- **(a)** A main-agent message (no parent) with a tool call named `Agent` means it delegated. Line 143 records `block.input["subagent_type"]` (who), not the task text.
- **(b)** Any message **with** a `parent_tool_use_id` came from a subagent, so its tool calls go in `subagent_tool_calls`.
- `"Task"` is the old name for the `Agent` tool.
- Line 139 first keeps only tool calls; lines 141-143 then decide whose they are.

### Q10c. Why give subagents a cheaper model (`"haiku"`)? When is that wrong?
**You said** ✅: Fine for simple tasks; wrong for complex ones.

**Answer:** Each subagent has a narrow job, a focused prompt and 2 tools, and can run several times per message, so the savings add up. It's wrong when the decision is subtle **and** a mistake is expensive. **Decide by measuring**: run the evals with haiku and with a bigger model, and compare quality against cost.

---

## Task 9b: Disputes specialist ([subagents.py:38-70](src/triage/subagents.py#L38-L70))

### Q11. How does the main agent pick between `disputes-specialist` and `fraud-investigator`? What if it kept picking wrong?
**You said** 🟡: The system prompt guides it; add instructions to the spec to tell them apart.

**Answer:** The **descriptions** do most of the work; the main agent sees them in the `Agent` tool. Your disputes description already says "Not for payments the customer says they didn't make". If it still picked wrong:
1. **Look at the wrong cases first.** Was the message really ambiguous?
2. **Sharpen the descriptions**, with clearer signals or short examples.
3. **Add those messages to the trajectory eval** so the fix is proven and can't quietly break again.

### Q11a. How would you test the routing (a) without the real model, and (b) with it?
**You said** ❌: Not sure.

**Answer:**
- **(a) `fake_run`** plays back messages **you wrote**, so it can't test the model's choice. It **can** test your wiring: `options.agents` contains both subagents with the right tools, and your summary reads a scripted `Agent` call with `subagent_type="disputes-specialist"` correctly.
- **(b) Live eval:** add dispute cases with `"expect_delegation": "disputes-specialist"` (and some ambiguous ones) to [trajectory_cases.jsonl](data/trajectory_cases.jsonl), run each a few times, and report how often it picked right.

```python
@pytest.mark.asyncio
async def test_summary_records_delegation_to_disputes(fake_run, registry, settings):
    fake_run.add([
        tool_call("Agent", tool_id="call-1", subagent_type="disputes-specialist",
                  prompt="Account ACC-1001. Customer says they were charged twice."),
        tool_call(sdk_tool_name("get_recent_transactions"), parent="call-1", account_id="ACC-1001"),
        text("Found a duplicate £40 charge.", parent="call-1"),
        text("We found the duplicate charge and are looking into it."),
        result("We found the duplicate charge and are looking into it."),
    ])
    summary = await run_orchestrator("Account: ACC-1001\nI was charged twice.", registry, settings)
    assert summary.delegations == ["disputes-specialist"]
    assert summary.subagent_tool_calls == [sdk_tool_name("get_recent_transactions")]
```

**One-liner:** "Unit tests check my wiring; the eval checks the model's choices. The fake can't tell me whether the model routes correctly, because I wrote its answers."

### Q11b. Adding a subagent meant changing both `SUBAGENTS` and the orchestrator prompt. What's the risk, and how would you avoid it?
**You said** ✅: Someone updates one and not the other. Build the prompt from the subagent list.

**Answer:** Also:
- **Simpler:** keep the system prompt to general rules and don't list subagents at all. The main agent already sees every description through the `Agent` tool.
- **Add a test** that every spec in `SUBAGENTS` appears in `options.agents`.

---

## Task 9c: Chat with subagents ([chat.py:66-76](src/triage/chat.py#L66-L76))

### Q12. On turn three, what does the main agent remember from turn one, when it used the fraud investigator? What does the investigator remember if called again?
**You said** ✅: The main agent remembers it used the investigator and the report; the subagent only gets what it's passed.

**Answer:**
- **Main agent:** the whole conversation, the task it wrote, and the **report** that came back. Not the subagent's own steps.
- **Investigator:** starts **completely fresh**, with no memory of turn one. If earlier findings matter, the main agent has to put them in the new task.
- Your **code** sees every subagent message in the stream, but the main agent's **model** only sees the report. To give the main agent more, ask the subagent to put it in its report.

**One-liner:** "The main agent has memory; subagents start fresh every time and only know what's in their task."

### Q12a. If the main agent calls `lookup_account` itself, without delegating, where does that call end up in `OrchestratorSummary`? ([subagents.py:135-144](src/triage/subagents.py#L135-L144))
**You said** ✅: It isn't recorded.

**Answer:** It's **dropped**. The loop only has two branches: has a parent goes to `subagent_tool_calls`, and an `Agent` call goes to `delegations`. So a run where the main agent did the work itself looks like it did nothing. (The audit hook still logs it.) Fix: add an `else`:

```python
            else:                       # main agent's own tool call
                main_tool_calls.append(block.name)
```

---

## Task 10: Assessment ([assessment.py:45-55](src/triage/assessment.py#L45-L55))

### Q13. What is the `StructuredOutput` tool call, where does it come from, and why leave it out of `tool_calls`?
**You said** ❌: Not sure.

**Answer:** When you set `output_format`, the SDK quietly gives the agent an extra tool called `StructuredOutput`. The agent finishes by "calling" it with its final JSON answer. The SDK checks that against your schema, and the valid version lands in `ResultMessage.structured_output`. Leave it out because **it isn't an action**, just how the answer is delivered. Keeping it adds noise to every run, breaks "only called X" checks, and shows up more than once on retries.

**One-liner:** "`StructuredOutput` is how the agent hands in its answer, not something it did."

(You skipped the rest of Task 10.)

---

## Task 11: Debugging ([debug_agent.py](src/triage/debug_agent.py))

### Q14. The check in `check_escalation` never runs, and nothing raises. What stops it? (lines 50-67)
**You said** 🟡: Bare tool names ✅, `escalate_to_human` is pre-approved ✅, then (with a nudge) `dontAsk` ✅, but flipped: "anything **in** allowed_tools is denied" ❌.

**Answer:** Three blockers, and **all three** must be fixed:

| Line | Bug | Fix |
|---|---|---|
| 26, 55 | Bare names match nothing | `sdk_tool_name(...)` |
| 55 | `escalate_to_human` is pre-approved, so it skips the check | Remove it from `allowed_tools` |
| 56 | `dontAsk` refuses anything **not** pre-approved | `permission_mode="default"` |

Fixing only the name makes things worse in a way: the tool becomes pre-approved and still skips the check.

### Q14a. Compare `debug_agent.py:32` with `permissions.py:28`. Why won't the colleague's `check` work as a `can_use_tool` callback?
**You said** ❌: Not sure.

**Answer:** It's `def check`, not **`async def check`**. The SDK does `await self.can_use_tool(...)`. A plain function returns a result object, which can't be awaited, so you get a `TypeError`. **The SDK catches it**, so the tool call just fails and your code sees nothing. Catch it with a unit test that does `await check(...)` directly.

### Q14b. Compare the colleague's hook (lines 42-47) with yours (hooks.py:12-26). What two things are wrong?
**You said** ✅: Wrong return shape, and a `KeyError` if there's no reason.

**Answer:**
1. **Wrong shape.** A deny must be `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "..."}}`. A top-level `"decision"` only accepts `"block"`, so `"decision": "deny"` isn't a valid deny.
2. **`input_data["tool_input"]["reason"]`** crashes on a missing reason, which is the vaguest reason of all. Use `.get("reason")` plus an `isinstance(reason, str)` check.

### Q14c. What's wrong with `collect_answer`? (lines 70-79)
**You said** 🟡: It returns the first text Claude writes ✅.

**Answer:** That one, plus three more:
- **No `parent_tool_use_id` check**, so a subagent's notes could be returned.
- **Ignores `ResultMessage`**, so turns are 0, cost is `None`, and a run that hit the turn limit **looks like a success**.
- **Line 84 calls `query()` directly** instead of `runner.run`, so tests can't use the fake. That's why none of these bugs were caught.

Fix: delete it and use `summarise_run` with `runner.run`.

**One-liner:** "None of these raise errors, so I'd rely on tests that check behaviour, and watch `permission_denials` and the audit log."

---

## Task 12: Trajectory eval ([trajectory.py](src/triage/evals/trajectory.py))

### Q15. Case `t01` passes 2 of 3 runs. Is it passing? Why run cases more than once? What next? (lines 126-146, 163-166)
**You said** ✅: It passes but isn't reliable; run several times to check repeatability; look at the failed run and adjust prompts or descriptions.

**Answer:** Also:
1. **Say what 2/3 means here.** `t01` is a fraud case. Failing 1 in 3 means about one in three fraud reports might not reach a person. For a bank, that's a fail.
2. **Start from the report.** It says which check failed. Read that run's messages before changing prompts.
3. **3 runs is a small sample.** Run it 10-20 times before and after a fix.

### Q15a. Why not check an exact order, like "lookup_account, then Agent, then escalate_to_human"? (lines 110-111)
**You said** 🟡: A fixed path takes away the agent's flexibility.

**Answer:** **There's usually more than one correct path**, and a strict check fails good runs. Skipping the lookup, or looking up twice, still gets the right outcome. A strict check makes the eval noisy, so real failures get lost. Check **what matters** (did it escalate, delegate correctly, avoid banned tools). The exception: check a specific order when it matters for **safety**, e.g. "look up the account before escalating".

---

## Task 13: LLM judge ([judge.py:23-33](src/triage/evals/judge.py#L23-L33))

### Q16. Why does the judge have its own fixed model, and no tools?
**You said** 🟡: Reduce self-preference bias ✅; the judge only evaluates, so it needs no tools ✅.

**Answer:** The missing point is **"fixed"**: the judge is your **measuring stick**. If the agent and the judge both change and scores move, you can't tell which one changed. No tools also means:
- every grade is based on the same evidence (just the message and the reply), and
- **no side effects**: a judge with bank tools could escalate while grading.

### Q16a. A run passes the trajectory checks but the judge fails the reply. Which do you trust? (trajectory.py:129-142)
**You said** ❌: Trust the trajectory checks, because they're deterministic.

**Answer:** **Neither wins automatically. They measure different things.** Trajectory checks ask "did it **do** the right things?"; the judge asks "was the **reply** any good?". A run can escalate correctly and still tell the customer "we found no fraud". Also, a failed verdict isn't an error: `verdict.error` only means the judge couldn't produce a verdict, and a fail comes with `reasons`. Next steps:
1. Read the judge's `reasons` and the reply yourself.
2. If the reply is bad, fix the agent.
3. If the reply is fine, fix the judge's rubric. Measuring how often the judge is wrong is what Task 14 is for.

---

## Task 14 (not answered, we moved to priorities)

### Q17. Why isn't agreement enough, so you also report Cohen's kappa? If 90% of the human labels are "pass", what does a judge that always says "pass" score? ([calibration.py:25-43](src/triage/evals/calibration.py#L25-L43))
**Answer:** It scores **90% agreement** without looking at anything. Kappa removes the agreement you'd get by chance, so that judge scores **kappa = 0**. Agreement alone can make a useless judge look good when one label is much more common.

---

## Recurring lessons

1. **The SDK fails silently.** Wrong tool names, a missing matcher, `dontAsk` with `can_use_tool`, `def` instead of `async def`, closures in loops: none of them raise. Test behaviour, and check `permission_denials` and the audit log.
2. **Permission order:** hooks → deny rules → ask rules → mode → `allowed_tools` → `can_use_tool`. Anything in `allowed_tools` skips `can_use_tool`. `dontAsk` refuses everything not pre-approved.
3. **When the agent can't finish, fall back to a person, not a guess.**
4. **Subagents start fresh.** They see only their own prompt and the task message.
5. **`parent_tool_use_id`** = the ID of the `Agent` call that started the subagent. Use it to split main-agent and subagent messages.
6. **Rules that must always hold go in code**, not the prompt.
7. **Unit tests with `fake_run` check your wiring; live evals check the model's choices.**

## Things you asked about along the way

- **Tool inputs:** `block.input` on a `ToolUseBlock` (`.get()` for fields, and check `block.name` first). In a hook it's `input_data["tool_input"]`; in `can_use_tool` it's the `input_data` argument.
- **Tool outputs:** a `ToolResultBlock` inside a `UserMessage`, linked by `tool_use_id`. No task uses it; it's useful for debugging (as in your [test.py](src/triage/test.py)).
- **`_wrap`** ([sdk_tools.py:24-35](src/triage/sdk_tools.py#L24-L35)): turns a plain bank function into an SDK tool. It registers the tool, calls `source.func(**args)`, and returns JSON text, or the error with `is_error: True`.
- **How `input_data` reaches `check`** ([permissions.py:24-41](src/triage/permissions.py#L24-L41)): `make_permission_check` runs once and returns `check`. The SDK later calls `check(tool_name, input_data, context)` on each tool call. `customer_account` is remembered by closure, which is why it's built as a function that returns a function.
