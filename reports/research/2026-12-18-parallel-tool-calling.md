# Parallel tool calling: can the harness get DeepSeek's time saving?

Date: 2026-12-18 (JST). Research only: no code changed, no run started, no request sent to the model servers.
Measured on 12 finished local runs of 12-17 and 12-18 plus the paused hosted run, from their transcripts.

## Summary and recommendation

**Recommendation: do not build it as a feature. We already have it, and what is left is worth about 2% of a run.
Measure two small things instead, and look at one larger lever the measurement turned up.**

1. **The technique is already live in the harness.** The framework runs every tool call of one model reply at the
   same time, the server and the model both produce replies with several calls, and the `read_file` description
   already tells the model to "ask for them in one reply, one call each".
2. **The local model already does it in half its working replies.** Of 976 replies that called working tools,
   473 (48%) carried two or more calls; 68% of all working tool calls arrived in such a reply.
3. **Little is left to batch.** Of the 503 single-call turns, 60 (12%) were reads or writes that could have joined
   the turn before (52 reads, 8 writes to different files). By a stricter test (the file's name was already in the
   request) it is 29 reads (6%).
4. **Upper bound on time saved: 4.2% of model time, about 4 minutes of a 98-minute run.** A realistic figure is
   1 to 2.5% (an estimate), which is inside the run-to-run noise.
5. **Why so small:** half of all model time (50.5%) is spent in replies with no tool call at all (drafting files,
   writing documents), 16% in structured answers. Single-call tool turns are only 15% of model time, and most of
   those are steps that depend on the one before (edit, then run the tests).
6. **Two findings worth more than the article's idea:**
   - In "parallel" execution mode the runs measured had on average only **1.02 to 1.26 model requests in flight**,
     because the model's measured profile caps a run at 1 (sometimes 2) requests at once. The harness's own
     parallelism is mostly idle in this batch; the GPUs are shared across runs instead.
   - A reply that holds both a file write and a command runs them at the same time, with no order between them
     (10 replies in 12 runs). That is a correctness risk, not a speed item.

DeepSeek published no number for the time saved, so there is no target figure to compare against.

## 1. What DeepSeek actually shipped

**The release.** DeepSeek-V4.1-Flash-1214, released 2026-12-14, open weights under MIT, an update of the October
build (1017) with new post-training weights.

**What DeepSeek says** (model card, https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214, read 2026-12-18):
compared with the October build it "keeps total output length comparable while using parallel tool calling to
substantially reduce tool-call round trips and wait time", "dramatically shortening end-to-end task completion
time". The news post (https://api-docs.deepseek.com/news/news261214/) says the same and adds "API calls remain
unchanged".

**What was measured.** Two charts of pass rate against wall-clock time, on DeepSWE v1.1 (coding) and
Terminal-Bench 4.1 (long tasks), run with the Claude Code harness. Terminal-Bench 4.1 rose from 39.2 to 61.1.
**No percentage or minutes saved is given anywhere in the text**; the values exist only in the chart images, which I
could not read. Secondary coverage confirms this: "provides no percentage speedup" and no controlled comparison that
isolates parallel calling (AlphaSignal, 2026-12-15,
https://alphasignal.ai/news/deepseek-s-v4-1-flash-1214-cuts-agent-latency-with-parallel-tool-calls; The Decoder,
https://the-decoder.com/deepseeks-v4-1-flash-1214-update-speeds-up-agents-with-parallel-tool-calls-and-expanded-computer-control/).
All figures are DeepSeek's own; no independent result was found.

**Model, server or framework?** Three layers are involved, and DeepSeek changed only the first:

| Layer | What it does | Who provides it |
|---|---|---|
| The model | Decides to write several calls in one reply when the steps do not depend on each other | Trained in (this is the 1214 change: a habit of the weights, not a new API) |
| The server and chat template | Lets a reply hold several calls and parses them into a list | Already standard in OpenAI-style APIs; nothing new in the release |
| The agent framework | Runs the calls of one reply at the same time and returns all results together | The harness the model is run in (Claude Code in their tests; LangGraph in ours) |

So the article describes a model that learned to use something the server and framework layers already offered.
The same gain is available to any model that already batches its calls, in any harness that runs them together.

**The one controlled measurement found** is not DeepSeek's: the W&D paper (arXiv 2602.07359, February 2026,
https://arxiv.org/abs/2602.07359) on web-research tasks. With GPT-5 Medium, three calls per turn against one cut
turns from 45.7 to 23.8, wall-clock time by 40.6% (1,522 s to 904 s) and cost by 35.9%, with accuracy 66% to 68%.
That workload is many independent web searches, the best case for batching. Our workload is the opposite (see
section 3).

## 2. How the harness calls tools today

- **Several calls in one reply are run at the same time.** Stage agents are built by `create_deep_agent`
  (`src/app/agents/role_agent.py`); tool calls are run by LangGraph's tool node (langgraph 1.2.11,
  langgraph-prebuilt 1.1.0 in the worker), which hands all calls of one reply to a thread pool
  (`executor.map(self._run_one, ...)`). Nothing in the harness turns this off.
- **The harness does not send `parallel_tool_calls`.** The only mention in `src/` removes it from one side request
  (`src/app/agents/structured_extraction.py`). The client library sends it only when asked to, so the server's
  default applies. (Inferred from the code; I did not capture a request.)
- **The harness already measures the ability.** The model diagnosis has a check "two calls in one reply"
  (`src/app/models/diagnostics.py`, shown on the capabilities page as "Several calls in one reply"). The served
  Qwen4 file passed 3 of 3. For comparison, both gpt-oss models scored 0 of 3.
- **The model is already told to batch reads.** `src/app/agents/reader_descriptions.py`, in the `read_file`
  description: "When the work needs several files, ask for them in one reply, one call each." Only `read_file`
  says it; `grep`, `ls` and the write tools do not.
- **The harness has already paid for the side effects of batching**, which shows how common it is:
  `edits_together.py` (several edits to one file that only parse together), `line_batches.py` (line numbers
  shifted by an earlier edit of the same reply), `reply_surplus.py`, `approval.py` (one approval covering several
  held calls).

**What is safe to run together**

| Kind | Together today | Protection | Safe? |
|---|---|---|---|
| Reads (`read_file`, `ls`, `glob`, `grep`) | Yes | None needed | Yes |
| Writes and edits | Started together, applied one at a time | `_MUTATION_LOCK` in `src/app/tools/repository.py`; order is "whatever order the threads take the lock" | Different files: yes. Same file: handled by the two modules above |
| Commands and the test runner | Started together, run one at a time per workspace | `_WORKSPACE_COMMAND_LOCKS` in `src/app/tools/sandbox.py` | Yes, but the order is not the reply's order |
| A write and a command in one reply | Yes, at the same time | **None: the two locks are different** | **No.** The command can run before the write lands |

On the last row: 10 such replies occurred in the 12 runs. In the ones I opened, the command's result was logged
before the write's result (for example `edit_artifact` + `run_terminal_command`), so the tests may have run on the
file as it was before the edit. I could not confirm from the transcript whether any run's outcome changed.

## 3. What the model and server do, and what the runs show

**Server and template.** llama.cpp's function-calling document says "Multiple/parallel tool calling is supported on
some models but disabled by default", enabled by `"parallel_tool_calls": true` in the request
(https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md). The transcripts contradict a hard
"off": the harness does not send the flag, and 48% of working replies hold several calls. I could not verify why
(the template handler for this model, the server build, or olla), because that needs a request to the server. The
practical answer is settled by the records: the server returns several calls per reply, and all were valid (0
invalid tool calls in 2,047 replies). The hosted model (claude-sonnet-5) allows several calls per reply by default
and the harness does not disable it.

**The runs.** Twelve finished local runs (Qwen4 35B A3B GSQ-RCO, parallel mode), 34 to 195 active minutes:
tasks-api, wordstats-cli, fullstack-bookmarks-py, web-todo-react, openhours-lib, fullstack-reading-list,
guestbook-app, isbn-lib, league-api, tipsplit-page, roombook-api, numerals-lib.

*Calls per reply (working tools only; structured answers left out):*

| Calls in the reply | Replies | Share |
|---|---|---|
| 1 | 503 | 51.5% |
| 2 | 397 | 40.7% |
| 3 or more | 76 | 7.8% |

What the multi-call replies held: reads only 281, writes only 67, commands only 61, reads with a command 48, a
write with a command or validation 10, reads with a write 3.

*Could the single-call turns have been batched?*

| Test | Turns | Share of the 503 |
|---|---|---|
| A read directly after another read-only reply, same stage (loose: assumes it did not depend on the first) | 52 | 10.3% |
| The same, and the file's name was already in the request and it is a different file (strict) | 29 | 5.8% |
| A write directly after a write to a different file | 8 | 1.6% |
| **All batchable, loose** | **60** | **11.9%** |

The rest are steps that need the previous result. The most common pairs of consecutive single-call turns:
command then command (36), edit then validation (32), edit then command (31), edit then edit (25), read then
edit (23), write then command (21). Read then read is 14.

*Where the time goes (sum over the 12 runs; sums can exceed wall-clock because stages overlap):*

| | Seconds | Share |
|---|---|---|
| Waiting on the model | 61,566 | 75.7% |
| Commands the harness runs itself (tests, acceptance runs, start, install) | 14,229 | 17.5% |
| Tools the model called | 5,531 | 6.8% |

*Model time by kind of reply:* no tool call (drafts, documents) 50.5%; structured answer 16.1%; two or more
working calls 18.4%; one working call 15.0%.

**The estimate.**

- **Upper bound:** if every batchable turn above had joined the turn before it and cost nothing extra, the saving
  is 3,091 s of 73,605 s of model time: **4.2%**, or about **4 minutes of the average 98-minute run**.
- **Strict reads only:** 1,849 s, 2.5%.
- **Realistic (estimate): 1 to 2.5%, one to two and a half minutes a run.** A prompt rule moves only part of the
  remaining turns, and the merged reply still has to write the extra calls.
- Running tools faster cannot help: all model-called tools together are 6.8% of the time and commands are
  deliberately run one at a time per workspace.

**The hosted run** (claude-sonnet-5, the paused medium run; counts only, its timings are not usable because it was
paused and resumed): 348 working replies, 254 single-call (73%), 62 with two, 32 with three or more. 68 of the 254
single-call turns (27%) were batchable by the loose test. So Sonnet in this harness batches less than the local
Qwen, and the opportunity there is about twice as large. On a hosted model each avoided round trip also avoids
paying for the whole conversation again as input.

## 4. Other ways to use parallelism

| Idea | Status here | Notes |
|---|---|---|
| Independent files, work orders, fixes, reviews and consultations at once | **Have it**: parallel execution mode (`Send` fan-out, width `concurrent_requests()`) | See the finding below |
| Files drafted one call each, several at once | **Have it**: fast delivery drafting (`src/app/graph/drafting.py`), optional waves | This is where half the model time is |
| Giving a stage its files before it asks | **Have it** in several forms: ranges chosen before the work opens (`ranges_chosen`), the workspace digest, project memory | Likely why so few reads are left to batch |
| Tests run by the harness after a write, result in the write's reply | **Built and ON** (corrected 12-18 afternoon; see `2026-12-18-verify-after-write-measurement-plan.md`): `VERIFY_AFTER_WRITE` (fix stages only) | Aims at the largest sequential pattern: 95 of the single-call pairs are "write or edit, then run" |
| Speculative reads (the harness reads what the model will probably ask for next) | New | Gain bounded by the same 4%; adds prompt length. Not recommended |
| Several candidate fixes at once in idle slots | **Have it**: `candidate_fixes_when_stuck.py`, `first_try_candidates.py` | Needs idle slots, see below |

**Finding: the parallel mode is mostly idle in this batch.** All 12 runs were in parallel mode, but the average
number of model requests in flight, while any was, was 1.02 to 1.26 (peak 3 to 6). Each run recorded "set from the
model's diagnosis: at most 1 requests at once" (three runs also 2), applied by `PROFILE_FROM_DIAGNOSIS` from the
concurrency probe. With four runs sharing two GPU servers this is probably the right setting: total throughput is
fixed, and width inside one run would only take it from another. But it means the time a single run takes is set
almost entirely by the server's speed, not by the harness. It should be re-measured when the inference engine is
replaced: if the new engine gains throughput from concurrent requests, raising this cap is worth far more than
tool batching, because it applies to the 50% of model time spent drafting.

## 5. Risks and costs of pushing batching further

- **Ordering.** Calls of one reply have no guaranteed order. Reads are safe. A write with a command is not (section
  2). Encouraging more batching without fixing that makes the risk more frequent.
- **A failed call in a batch.** Each call gets its own result, so one failure does not lose the others; but the
  model cannot react to the first result before the second call runs. A wrong first guess costs every call that
  followed from it. One commenter on the DeepSeek release describes exactly this.
- **Accuracy.** Published numbers are mixed. W&D: on GPT-5, 3 calls per turn helped (66% to 68%), but 5 and 8 calls
  per turn hurt (60%, 63%), and letting the model choose did not beat a fixed schedule. For open models the gain
  was small (DeepSeek-V3.2 38% to 39%; Qwen3-235B 8% to 11%, with more turns, not fewer). Single runs on 100 tasks,
  no variance reported. No source measured tool-selection accuracy for a model of our size.
- **Prompt changes.** A new sentence in tool descriptions or stage prompts. It changes the stable prefix of every
  request. It needs the banned-word test, and it must be worded for any stack and any product.
- **Context.** Batched reads put more text into the conversation in one step; stages near their room would reach
  summarising sooner.
- **GPU load.** No change. Batching sends fewer requests, not more, and tools run on the worker, not the GPUs.
- **Testing without disturbing the quality results.** Any change waits for a run boundary and a new frozen version.
  A prompt change would go behind a switch, off by default, with a measuring pair per family. The expected effect
  (1 to 2.5%) is smaller than the difference between two runs of the same family, so a pair could not show it;
  the turn counts from the transcript analysis used here are the only measure sensitive enough.

## 6. Recommendation

**Do not build parallel tool calling; it is built. Do not add a batching prompt rule for the local model.**

In order of value:

1. **File for the next Fix batch: run a reply's calls in the reply's order when it holds both a write and a
   command** (reads stay concurrent). It is a correctness fix, so always on, no switch. Test: a reply with an edit
   and a command, where the command must see the edit; it fails on today's code. First step before building: open
   the 10 cases and check whether any command really ran on the old file. Effort: about half a day including the
   check.
2. **When the new inference engine is in, re-run the concurrency probe** and look at the cap on requests per run.
   No code. This is where in-run parallelism is actually lost today.
3. ~~Measure `VERIFY_AFTER_WRITE`~~ - it is already built and on since 2026-10-29 (LF.439), so there is nothing to switch; the plan found no fair A/B is affordable: it removes "write, then run the tests" round trips in
   fix stages. Decide by: calls per fix stage and defect-fix active minutes, hidden score unchanged.
4. **Optional, only if hosted runs continue:** a switch (for example `SEVERAL_LOOKS_IN_ONE_REPLY`, off by default)
   that adds the `read_file` sentence to `grep`, `ls` and `glob`. Decide by: share of single-call turns that were
   batchable (27% on the hosted run today) and input tokens billed per run. Effort: about two hours with its tests.
   Not worth it for the local model.

**Numbers that would change this advice:** a batchable share above about 25% of single-call turns on the local
model, or single-call tool turns above about 30% of model time. Today they are 12% and 15%. The analysis can be
re-run on any batch from the transcripts alone.

## What I could not verify

- DeepSeek's actual time saving: no figure in any text source; the charts' values were not readable.
- Why llama.cpp returns several calls per reply although its document says the feature is off by default.
- That the request really carries no `parallel_tool_calls` (read from code, not from a captured request).
- Whether any of the 10 write-with-command replies changed a run's outcome.
- The independence of the "loose" batchable reads: the transcript cannot show whether the model needed the first
  result to choose the second read. The strict test is the conservative end.
- Model time split between reading the prompt and writing the reply: the records hold one duration per call, and a
  fit against token counts was too noisy to use.
- The hosted run's timings (paused and resumed), and it is one unfinished medium run, not a comparable sample.
