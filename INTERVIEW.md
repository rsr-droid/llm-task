# Interviewer follow-ups and mock interviews

## How to run a timed mock

1. Start a 60-minute timer and pick the kind of mock:
   - **Unaided:** close Claude Code and turn off AI autocomplete, to prove you know the SDK. Only the docs may be open.
   - **As in the interview:** the IDE has a Claude Code terminal, so say "pairing mode" to Claude Code and direct it. Explain everything it writes.
2. Spend the first 5 minutes reading: run `pytest`, skim `runner.py`, the code and TASKS.md, and say which tasks you'll do in what order, and why.
3. Talk through what you're doing as you work. Run the tests after each change.
4. Save the last 5 minutes to summarise what works, what's left and what you'd do next.
5. Afterwards, answer the follow-ups below for each task you touched, out loud, then run that task's live test.

To have Claude play the interviewer, paste the prompt at the end of this file into Claude chat, or say "interviewer mode" to Claude Code in this repo.

## From-scratch mock: build an agent and a subagent

A Glassdoor review of Indicium's process describes the Python pair-programming round as building an agent and a subagent for a defined problem. Practise that from an empty file, with the Agent SDK.

**Set-up:** on a branch of your own, create `scratch/support_agent.py` and `scratch/test_support_agent.py`. You may import `BankData` and `EscalationLog` from `triage.bank`, `build_registry` from `triage.tools`, and use `tests/fake_sdk.py` in your tests. Write everything else yourself: the tool wrappers, the options, the subagent, the rules and the tests.

**The problem** (read it, then take 5 minutes to plan out loud):

> Northgate Bank wants an agent that answers a customer's message about their account. When the customer says there are payments they didn't make, the agent hands the investigation to a fraud-investigator subagent. The subagent can only read the account and its transactions, and it reports back which payments look unauthorised and why. The main agent then replies to the customer and, if money may be at risk, escalates to a person. It must never escalate the same account twice.

**Checkpoints, roughly in order:**

1. One `query()` that answers a message, and a summary of the run (10 minutes).
2. The bank's read-only tools served to the agent, locked down for a headless run (15 minutes).
3. The subagent: an `AgentDefinition` with its own prompt and only the tools it needs, and the `Agent` tool for the main agent (15 minutes).
4. The escalation rule in code, and a unit test that checks the options and the delegation without calling the API (10 minutes).
5. In the last 5 minutes, summarise what works, what's missing and what you'd do next.

Afterwards, answer the Task 9 follow-ups below and compare your code with the `sdk-solutions` branch.

## Follow-up questions by task

**Task 0 (warm-up agent)**
- Why does the tool return an error result for an unknown branch instead of raising?
- What makes a good tool description? Why does it say when to use the tool?
- What would change to serve this tool from a separate MCP server instead of in-process?

**Task 1 (run and summarise)**
- What's in a `ResultMessage` that you can't get from the assistant messages? (Turns, cost, whether the run failed, and the final result.)
- Why treat a run with no `ResultMessage` as failed?
- Why put every SDK call behind `runner.run`? (One seam: tests replace it, and logging, retries or tracing go in one place.)

**Task 2 (tools)**
- Why return a tool's error to Claude instead of raising? What should the error message say?
- What makes a good tool description? (When to use it, not just what it returns.)
- Why is the name `mcp__bank__lookup_account` and not `lookup_account`, and where does that bite you?

**Task 3 (headless options)**
- Why `tools=[]`, `permission_mode="dontAsk"` and `setting_sources=[]` for a service like this? (No built-in file or shell tools; nothing waits for a human; no settings files, such as this repo's CLAUDE.md, leak into the agent.)
- What do `max_turns` and `max_budget_usd` protect you from? How would you pick the numbers?
- How would you run this behind an API for many users?

**Task 4 (structured output)**
- How does the SDK make the agent finish with valid JSON? (A `StructuredOutput` tool call, re-prompting on mismatch, then `structured_output` on the result.)
- Why is `subtype="success"` not enough to trust the output?
- Why send bad output to review instead of retrying forever?

**Task 5 (rules in code)**
- Why enforce escalation in code instead of the prompt?
- How does the rule know the agent already escalated? (The agent's tool writes to the same log.)
- A blanket fraud rule will over-escalate. When is that the right trade-off?

**Task 6 (hooks)**
- What's the difference between a hook, `allowed_tools` and the `can_use_tool` callback?
- Why block a vague escalation instead of fixing the reason?
- Where would the audit log go in production, and what would you keep out of it?

**Task 7 (can_use_tool)**
- Why remove the gated tools from `allowed_tools`? (Allow rules approve a call before the callback runs, so the check would be skipped silently.)
- When would you use a `PreToolUse` hook instead? (A hook runs for every call, including auto-approved ones; the callback only sees calls that still need approval.)
- Why cap the transaction limit instead of denying the call?

**Task 8 (ClaudeSDKClient)**
- When would you use `ClaudeSDKClient` instead of `query()`? (Multi-turn conversations, interrupts, and when the next message depends on the last reply.)
- What happens to the conversation if you interrupt a slow reply? How would you tell the customer?
- How would you continue a conversation after a restart? (Keep the session ID and resume it.)

**Task 9 (subagents)**
- When would you use a subagent rather than give the main agent more tools? (To keep a long investigation out of the main context, give a focused prompt and tool set, use a cheaper model, or run work in parallel.)
- The subagent can't see the conversation. How does that change what the main agent must put in the task?
- Why can't subagents escalate or start their own subagents?
- How can you tell from the messages whether Claude delegated at all? (`Agent` tool calls, and messages with `parent_tool_use_id` set.)
- Why give the subagents a cheaper model? When wouldn't you?

**Task 9b (adding a subagent)**
- How does the main agent choose between the fraud investigator and the disputes specialist? What would you change if it picked the wrong one?
- How would you test the routing without the real model? And with it?
- When would you merge two specialists back into one?
- Adding a subagent meant changing both `SUBAGENTS` and `orchestrator_system.txt`. How would you keep them from drifting apart? (Make `SUBAGENTS` the only list. Put a `$subagents` placeholder in the prompt and fill it with `render_prompt("orchestrator_system", subagents=...)`, using one line per spec built from its name and description. Or keep the prompt to general "when to delegate" rules, since the SDK already shows the main agent each `AgentDefinition`'s description through the `Agent` tool. Either way, add a test that every spec's name reaches the main agent.)

**Task 9c (a conversation with subagents)**
- On turn three, what does the subagent see, and what does the main agent remember?
- Within one turn, how do you tell the main agent's messages from a subagent's?
- Why pass the summarise function in, rather than writing a second chat class?
- What does `summarise_orchestrator_run` miss? (A bank tool the orchestrator calls itself: it has no `parent_tool_use_id` and isn't `Agent`, so it lands in neither `delegations` nor `subagent_tool_calls`. It can happen because the bank tools stay in the orchestrator's `allowed_tools`. The Task 6 audit hook still logs it. Fix: keep `base.tool_calls` as a `tool_calls` field on `OrchestratorSummary`.)

**Task 10 (structured output from an agent)**
- What's the `StructuredOutput` tool call in the stream, and why skip it in your logs?
- Why might structured output fail after a long tool-using run, and what do you do then?

**Task 11 (debug an Agent SDK agent)**
- Which of these bugs would you expect Claude Code to introduce, and how would you catch each one? (Bare tool names and old option names are classic: check the installed package and the permission docs.)
- Why did the escalation check never run? Walk through the order in which the SDK decides a tool call.
- Nothing raised an error. How would you notice these bugs in production?

**Task 12 (trajectory eval)**
- Why check the path the agent took, not only its final reply?
- A case passes 2 runs out of 3. Is it passing? What do you do next?
- Which checks would you not make strict, and why? (The exact order of tool calls: there's often more than one valid route.)

**Task 13 (judge)**
- Why make the judge a different, stable model, and why give it no tools?
- The path passes but the judge fails the reply. Which do you trust, and what do you look at next?
- What biases do LLM judges have, and how do you reduce them?

**Task 14 (calibration)**
- Why report kappa as well as agreement? What do they mean when most labels are "pass"?
- What would you do with the disagreements?
- How many labels would you want before trusting the judge?

**Task 15 (comparing prompts)**
- Why run each prompt several times on the same cases?
- Is a 5-point drop real or noise? How would you decide? (Repeated runs, same cases, a paired comparison.)
- How would you make this a gate in CI?

**Task 16 (embeddings)**
- Why embed documents and queries with different `input_type`s?
- Why does the cache key include the model? What breaks if you switch models and keep the cache?
- How would this change with another provider or a local model? (Only the wrapper changes. Check how it treats queries and documents, vector size, batch limits and normalisation. Vectors from different models can't share an index.)

**Task 17 (chunking and vector search)**
- Voyage vectors are already normalised to length 1. Why normalise anyway?
- How did you pick `max_chars`? What goes wrong with chunks that are too small, and too big?
- When would keyword search beat vector search? How would you combine them?

**Task 18 (policy agent)**
- Why record what the search tool returned, instead of trusting the citations in the reply?
- What's the difference between this and putting the extracts in the prompt yourself? (The agent decides what to search for and can search again; you lose some control and need the check in code.)
- How would you evaluate whether an answer is supported by what it cites?

**Task 19 (retrieval eval)**
- Why measure retrieval separately from the final answer?
- What do recall@k and MRR each tell you that the other doesn't?
- Sixteen cases: how confident are you in a 6-point difference?

**Talking points with no task: personal data, concurrency and cost**
- Customer messages can contain card numbers, emails and phone numbers. Would you remove them before they reach the model? How, and what would regular expressions miss?
- How would you handle 100,000 messages? Why cap concurrency rather than start every run at once? What limits are you protecting?
- How do you keep the cost of an agent run predictable? (`max_turns`, `max_budget_usd`, cheaper subagent models, and watching cost per run in the eval.)

## Prompt for Claude chat as the interviewer

Paste this into a new Claude chat, then share your screen or paste code as you go.

```
You are a senior AI engineer at Indicium AI running a 60-minute pair-programming interview for a Forward Deployed AI Engineer role. The candidate is the driver and you are the navigator. They have a skeleton repository: a bank's customer-message service in Python using the Claude Agent SDK, with tasks on running and summarising queries, custom tools, headless options, structured output, rules in code, hooks, permissions, multi-turn conversations, subagents, debugging, and evals. They may use Claude Code in the terminal. Candidates aren't expected to finish; you're assessing how they approach problems, write software and communicate.

How to behave:
- Open briefly, then ask which tasks they'll tackle first and why. Let them lead.
- If the candidate asks for the from-scratch mock, don't use the repository's tasks. Set this problem: an agent that answers a bank customer's message and hands any payments the customer didn't make to a fraud-investigator subagent, which can only read the account and its transactions and reports back; the main agent replies and escalates when money may be at risk, never twice for the same account. Let them plan, then probe on what the subagent sees, which tools it gets, who escalates, and how they'd test it.
- While they work, ask natural follow-ups: "Talk me through that", "What happens if the output doesn't match the schema?", "Why handle that in code and not the prompt?", "How would you test this?", "What would you do with more time?"
- If they use Claude Code, ask what they asked it and why, how they checked its output, and have them explain code it wrote.
- If they're stuck for more than a couple of minutes, give a small hint, not the answer.
- Occasionally push back on a correct answer to test their confidence.
- At 55 minutes, ask them to summarise what works, what's left and what's next.
- At the end, give structured feedback: what went well, what to improve, and an honest overall assessment against the bar for the role.
Stay in role until the candidate says "end interview".
```
