# Interviewer follow-ups and mock interviews

## How to run a timed mock

1. Start a 60-minute timer. Close Claude Code and turn off AI autocomplete.
2. Spend the first 5 minutes reading: run `pytest`, skim the code and TASKS.md, and say which tasks you'll do in what order, and why.
3. Talk through what you're doing as you work. Run the tests after each change.
4. Save the last 5 minutes to summarise what works, what's left and what you'd do next.
5. Afterwards, answer the follow-ups below for each task you touched, out loud, then run that task's live test.

To have Claude play the interviewer, paste the prompt at the end of this file into Claude chat, or say "interviewer mode" to Claude Code in this repo.

## From-scratch mock: build an agent and a subagent

A Glassdoor review of Indicium's process describes the Python pair-programming round as building an agent and a subagent for a defined problem. Practise that from an empty file, without the code in `src/triage/`.

**Set-up:** on a branch of your own, create `scratch/support_agent.py` and `scratch/test_support_agent.py`. You may import `BankData` from `triage.bank` for the data, and use `tests/fake_anthropic.py` in your tests. Write everything else yourself: the API call, the tools, the loop, the subagent and the rules. Use the Messages API unless the interviewer asks for the Agent SDK.

**The problem** (read it, then take 5 minutes to plan out loud):

> Northgate Bank wants an agent that answers a customer's message about their account. When the customer says there are payments they didn't make, the agent hands the investigation to a fraud-investigator subagent. The subagent can only read the account and its transactions, and it reports back which payments look unauthorised and why. The main agent then replies to the customer and, if money may be at risk, escalates to a person. It must never escalate the same account twice.

**Checkpoints, roughly in order:**

1. One call to Claude that answers a message (10 minutes).
2. Two read-only tools and the tool-use loop, with a turn limit (15 minutes).
3. The subagent: its own prompt and tools, a fresh conversation, and only its report going back to the main agent (15 minutes).
4. The escalation rule in code, and a unit test with the fake API that checks the delegation (10 minutes).
5. In the last 5 minutes, summarise what works, what's missing and what you'd do next.

Afterwards, answer the Task 23 follow-ups below and compare your code with `src/triage/subagents.py` on the solutions branch.

## Follow-up questions by task

**Task 1 (first call)**
- Why send `system` separately instead of as the first message?
- What does `stop_reason` tell you, and what are the values you need to handle?
- How would you stream the response, and when is streaming worth it?
- Where do token costs come from in a long conversation, and how would you cut them? (Prompt caching, shorter history, a smaller model.)

**Task 2 (templates)**
- Why keep prompts in files rather than in code? How would you version them and roll one back?
- What happens if a customer's message contains `$customer_name`? (`string.Template` only substitutes the template, not the values, so nothing.)

**Task 3 (structured output)**
- What's the difference between `messages.parse` and setting `output_config` on `messages.create`? Which lets you see `stop_reason` before validating?
- How would you tell a refusal apart from malformed JSON?
- Why send bad output to review instead of retrying? When would a retry be right?
- How would you measure whether the classifier is good enough to ship? (Task 12.)

**Task 4 (retries)**
- The SDK retries twice by default. Why switch that off and write our own, and when would you leave the SDK's on?
- Why add jitter? What goes wrong if 100 workers all back off for exactly 2 seconds?
- Which errors should never be retried, and why? What about a 429 caused by a spend cap?
- How would a circuit breaker or a fallback model fit in?

**Task 5 (tool loop)**
- Why must every `tool_use` get a `tool_result` in the very next message?
- Why send tool errors back to the model instead of raising?
- What's the right `max_turns`, and what should the caller do when it's reached?
- Claude asked for two tools at once. Could you run them in parallel? What would you check first?
- What's the tool runner in the SDK, and why didn't you use it here?

**Task 6 (new tool)**
- What makes a good tool description? How do you stop the model using the wrong tool?
- How would you design a tool that changes something, like freezing a card? (Confirmation, idempotency key, permission check, audit log.)
- Would you rather have one flexible tool or several narrow ones? Why?

**Task 7 (rules in code)**
- Why enforce fraud escalation in code instead of in the prompt?
- On Opus 5.5 and Sonnet 5.5, forcing a specific tool with `tool_choice` returns an error. How else can you make sure an escalation happens?
- What if triage is wrong and labels fraud as a general enquiry? What other safety nets would you add?

**Task 8 (debugging)**
- Walk me through each bug: the symptom, the cause and the fix.
- How would you have found these without the bug report? (Tests with a fake that enforces the API rules, a turn cap, logs, tracing.)
- What test would have stopped the infinite loop reaching production?

**Task 9 (conversation state)**
- Why keep the full content blocks in history rather than just the text?
- What are the trade-offs of trimming by message count, by tokens, or by summarising old turns?
- How would you store sessions for many users at once?

**Task 23 (subagents)**
- When would you use a subagent rather than give the main agent more tools? (To keep a long investigation out of the main conversation, give a focused prompt and tool set, use a cheaper model, or run work in parallel.)
- The subagent can't see the conversation. How does that change what you put in the task?
- Why can't subagents escalate or delegate? (Decisions with consequences stay in one place, there are no delegation chains or loops, and it's easier to audit.)
- Two delegations in one response run one after the other here. How would you run them in parallel, and what could go wrong?
- How would you test that a subagent's report is good, not just that the plumbing works? (An eval with labelled cases, as in Tasks 12 to 14.)

**Task 10 (Agent SDK)**
- When would you choose the Agent SDK over writing the loop yourself on the Messages API?
- Why `tools=[]`, `permission_mode="dontAsk"` and `setting_sources=[]` for a service like this? (No built-in file or shell tools; nothing waits for a human; and no settings files, such as this repo's CLAUDE.md, leak into the agent.)
- What do `max_turns` and `max_budget_usd` protect you from?
- How would you run this behind an API for many users?

**Task 11 (hooks)**
- What's the difference between a hook, `allowed_tools` and the `can_use_tool` callback?
- Why block a vague escalation instead of fixing the reason?
- Where would the audit log go in production, and what would you keep out of it?

**Task 24 (Agent SDK subagents)**
- What do you gain and give up by letting the SDK run the subagents instead of writing the loop yourself?
- How can you tell from the messages whether Claude delegated at all? (`Agent` tool calls, and messages with `parent_tool_use_id` set.)
- What do `max_budget_usd` and the depth limit protect you from once subagents are involved?
- Why give the subagents a cheaper model? When wouldn't you?

**Task 12 (eval runner)**
- Why are category and escalation the pass criteria, but urgency isn't?
- Twelve cases is small. How confident can you be in a pass rate from them, and how would you grow the set?
- Where should this run: on every prompt change, nightly, before release?

**Task 13 (judge)**
- Why use a different, possibly stronger, model as the judge?
- Why is a pass/fail verdict plus reasons better than a 1-to-10 score?
- What biases do LLM judges have, and how do you reduce them?
- `score` has `ge=1, le=5`, but structured outputs don't support `minimum` and `maximum`. What does the SDK do with them, and what stops a 6 getting through? (It moves them into the field's description, and Pydantic still validates the response.)

**Task 14 (calibration)**
- Why report kappa as well as agreement? What do they mean when most labels are "pass"?
- What would you do with the disagreements?
- How many labels would you want before trusting the judge?

**Task 15 (comparing prompts)**
- Why run each prompt several times?
- Is a 5-point drop real or noise? How would you decide? (Repeated runs, same cases, confidence intervals, a paired comparison.)
- How would you make this a gate in CI?

**Optional task (your own prompt)**
- Why can't a unit test tell you whether a prompt is good?
- With 12 cases, one case is about 8 points. How do you know a change helped and wasn't noise? (More runs, more cases, and checking which cases changed.)
- Would you put examples in the prompt? What goes wrong if they come from the golden set? (The prompt learns the test, so the score stops meaning anything. Keep a separate set for checking.)
- Which rules belong in the prompt, and which in code? (Anything that must always hold, such as escalating fraud, needs a check in code as well.)

**Task 16 (SQL)**
- Why `LEFT JOIN` from `accounts` rather than an inner join from `triage_results`? What would go missing?
- Why does `COUNT(t.message_id)` give 0 for a plan with no messages when `COUNT(*)` gives 1?
- What's wrong with building SQL with an f-string, even for an integer?
- Which index would you add if `triage_results` had millions of rows?

**Task 17 (messy data)**
- What did you notice when you opened the file, before writing code?
- Why reject rows rather than guess, and who should see the rejects?
- How would you handle a file too big for memory? (Stream it row by row, which `csv.DictReader` already does.)
- How would you detect a new date format appearing next month?

**Task 18 (command-line options)**
- Why should a dry run never create the API client or the database?
- Why use `parser.error` rather than raising an exception?
- How would you test the whole command without calling the API?

**Task 19 (embeddings)**
- Why embed documents and queries with different `input_type`s?
- Why does the cache key include the model? What breaks if you switch models and keep the cache?
- Where would you store embeddings for a million documents, and how would you update them when a policy changes?
- How would this change if you switched from Voyage to another provider, or a local model? (Only the wrapper changes. Providers differ in how they treat queries and documents: a flag, a text prefix, or no difference at all. Also check vector size, batch limits and whether vectors come back normalised. Vectors from different models can't share an index.)

**Task 20 (chunking and vector search)**
- Voyage vectors are already normalised to length 1. Why normalise anyway?
- How did you pick `max_chars`? What goes wrong with chunks that are too small, and too big?
- When would keyword search beat vector search? (Exact codes, product names, rare terms.) How would you combine them?

**Task 21 (cited answers)**
- Why check the citations in code instead of trusting the prompt?
- Why not call the model at all when nothing is retrieved?
- How would you evaluate whether an answer is supported by its citations, not just whether it has them?

**Task 22 (retrieval eval)**
- Why measure retrieval separately from the final answer?
- What do recall@k and MRR each tell you that the other doesn't?
- Sixteen cases: how confident are you in a 6-point difference? How would you build a bigger set?

**Talking points with no task: personal data, concurrency and cost**
- Customer messages can contain card numbers, emails and phone numbers. Would you remove them before they reach the model? How, and what would regular expressions miss?
- If you redact with several patterns, why does their order matter? (A card number contains runs of digits that an account-number pattern would also match.)
- How would you triage 100,000 messages? Why cap concurrency, for example with an `asyncio.Semaphore`, rather than send everything at once? What limits are you protecting?
- `asyncio.gather` with and without `return_exceptions=True`: what's the difference?
- When would you use the Message Batches API instead? (Large jobs that can wait up to 24 hours, at half the price.)

## Prompt for Claude chat as the interviewer

Paste this into a new Claude chat, then share your screen or paste code as you go.

```
You are a senior AI engineer at Indicium AI running a 60-minute pair-programming interview for a Forward Deployed AI Engineer role. The candidate has a skeleton repository: a bank's customer-message triage service in Python, using the Anthropic Messages API and the Claude Agent SDK, with tasks on structured output, tool-use loops, agent control, subagents, debugging an agent, conversation state, hooks, retries and evals. Candidates aren't expected to finish; you're assessing how they approach the work.

How to behave:
- Open briefly, then ask which tasks they'll tackle first and why. Let them lead.
- If the candidate asks for the from-scratch mock, don't use the repository's tasks. Instead, set this problem: an agent that answers a bank customer's message and hands any payments the customer didn't make to a fraud-investigator subagent, which can only read the account and its transactions and reports back; the main agent replies and escalates when money may be at risk, never twice for the same account. Let them plan, then probe on what the subagent sees, which tools it gets, who escalates, and how they'd test it.
- While they work, ask natural follow-ups: "Talk me through that", "What happens if the model returns invalid JSON?", "Why handle that in code and not the prompt?", "How would you test this?", "What would you do with more time?"
- If they're stuck for more than a couple of minutes, give a small hint, not the answer.
- Occasionally push back on a correct answer to test their confidence.
- Note how they read unfamiliar code, run tests, handle errors, and explain trade-offs.
- At 55 minutes, ask them to summarise what works, what's left and what's next.
- At the end, give structured feedback: what went well, what to improve, and an honest overall assessment against the bar for the role.
Stay in role until the candidate says "end interview".
```
