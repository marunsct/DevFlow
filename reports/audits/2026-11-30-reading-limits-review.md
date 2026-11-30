# Reading limits: design review (2026-11-30)

Read-only review of the subsystem that limits what a stage may read: `settled_answer.py`, `workspace_backend.py`,
`project_memory.py`, `reads_once_while_withheld.py`, `shell_reads.py`, `repeated_queries.py`, `read_after_a_change.py`,
`worked_out.py`, `deliberated_reads.py`. Nothing was changed, deployed or run in a workspace.

## 1. Verdict

- **The limits are cheap on small runs and expensive on medium ones.** Over 54 runs they refuse 10% of tool calls and
  cost 3.5% of model minutes directly. In the live medium run they cost 7.5% of model minutes.
- **One chain does most of the damage.** A stage whose thinking is switched off for the rest of it loses its looking
  tools; a summary then removes file text; the re-read is refused; three refusals take the read tool away whole; the
  stage is told it holds text it does not. 7% of stages are in this state and they take 53% of the withholding refusals.
- **The precise rules are fine; the whole-tool rules are not.** "Still in the conversation" was right 80 of 80 times.
  "Withheld at this point ... use what this conversation already holds" was right for 54% of reads (18% in the live run).
- **The limits stop about a quarter of redundant reads.** About 890 refused reads were of held text; 2,611 reads of
  held text still ran.
- **No loss of hidden score is visible**, but there are signs of harm: a stage that used all 40 calls with no answer
  and began again, and whole-file rewrites made after a refused read.
- **Proposal:** one rule decides a read (refused only when the request about to be sent holds those lines), the
  whole-tool withholding of reads goes except on the last two calls, and summaries keep what a stage is working on.
  Five packages in section 6.

## 2. How it was measured

- **Data:** the 54 transcripts changed since 11-26 00:00 UTC (629 MB; 14,114 tool calls, 14,956 replies, 7,141 model
  minutes), the live run `run-9e390449` among them (1,631 calls, 651 model minutes when read at about 18:00 JST).
- **Rule:** each tool result is matched to the rule whose words it carries; a whole-tool refusal is given its cause from
  the notice in the request that preceded it.
- **Model minutes:** the reply's time (request to response) times the share of its calls that were refused. This is
  the direct cost only; a restart or a wrong turn that follows is not in it.
- **"Held":** the request actually sent is rebuilt from the transcript (`carried` plus new messages). A refused read
  counts as held when at least 60% of up to ten distinctive lines of that file (from the nearest read or write of it in
  the run) are in that request; 20-60% is "partly"; below is "not held". The check found 210 of 210 project-memory
  pointers held in the live run, which is what the rule claims.
- **Limits of the method:** the file text may be an older version; 119 reads have no text to compare and are left out.

## 3. Cost per rule

| Rule (where) | 54 runs: calls | model min | reads held / not or partly | Live run: calls | min |
|---|---|---|---|---|---|
| Pointer to the project memory, no text returned (`project_memory`; status "success") | 748 | 125.5 | 600 / 44 | 210 (203 in one reply) | 4.0 |
| Tool withheld whole, "use what this conversation already holds" (`settled_answer.wrap_tool_call`) | 352 | 79.2 | 120 / 101 | 101 | 33.4 |
| - of which: thinking off for the stage, only acting tools offered (LF.1421) | 168 | 39.9 | 37 / 62 | 78 | 24.9 |
| - of which: last two calls of the budget (TR.6) | 133 | 31.3 | 52 / 33 | 22 | 8.5 |
| - of which: stall, same call, identical refusal or answer, read tool after 3 refusals, fixer must write | 51 | 8.0 | 31 / 6 | 1 | 0.0 |
| Read refused per file, lines still in the conversation (TR.2) | 86 | 14.6 | 80 / 0 | 14 | 2.8 |
| Read refused per file, memory holds the file whole | 82 | 9.7 | 76 / 1 | 4 | 1.3 |
| Lines already read in this visit while withheld (LF.1577) | 30 | 5.6 | 12 / 17 | 20 | 4.7 |
| The product's own code refused to a suite review (scope, not redundancy) | 134 | 12.5 | - | 6 | 0.5 |
| Writes withheld; a command repeated | 14 | 4.4 | - | 3 | 2.1 |
| **Total** | **1,446 (10.2%)** | **251.5 (3.5%)** | **888 / 163** | **358** | **48.8 (7.5%)** |

- Calls with status "error": 750 in 54 runs, about 690 of them these refusals. Live run: 155 of 1,631 (9.5%), 148 of
  them these refusals. The pointers are extra: they return no text but are recorded as successes.
- Replies in which every call was refused: 889 (220 model minutes, 3.1%). Live run: 137 of 1,143 (45 minutes, 7%).
- The live run's 203 pointers in one reply are the paging case fixed by LF.1829-1830, built but not yet deployed.
- Not in the table: the backend's repeat ladder held back a file's text 87 times (third identical read); its minutes
  were not measured. Notes added to a read that still returned its text: 414; to a listing or search: 130.
- Rungs that hardly fire in 54 runs: the backend's refusal at twelve repeated reads 0; its "two ways out" notice 3;
  "fixer must write" 3; the read tool taken after three refusals with thinking on 5.

## 4. Does a refusal hit text that is really gone?

- **All read refusals with a known answer: 1,051; 888 held (84%), 163 not or only partly held (16%).**
- Without the pointers: 407; 119 not or partly held (29%).
- By rule: still in the conversation 0 of 80 wrong; memory holds it whole 1 of 77; pointer 44 of 644 (7%); once per
  visit 17 of 29 (59%); whole-tool withholding 101 of 221 (46%).
- By cause of the whole-tool withholding: thinking off 62 of 99 (63%); last two calls 33 of 85 (39%).
- Live run: whole-tool reads 40 of 49 not or partly held; once per visit 17 of 19.
- Of the 118 not-held refusals by those two rules, 91 were of a file the stage had read earlier (a summary or a fitted
  request took it out) and 27 of a file it had never read in the stage.
- The once-per-visit refusal says so itself: "A summary may have taken their text out of this conversation; they are
  not given again."

## 5. Do the limits prevent more than they cost? Signs of harm

**What they prevent**
- The cases they were built for are real and in the code's own notes: 134 reads cycling three files to the step limit,
  27 identical reads in three minutes. No run since has had the limits off, so the saving today cannot be measured.
- A refusal does not save the call. The model call is already paid; only the result's tokens are saved. The saving is
  real only if the stage then moves on.
- After a reply with a refused call (1,066 cases): 23% sent the same call again, 15% another refused call, 15% wrote,
  24% answered, 24% made another call that ran. So 38% of refusals lead to another refusal.
- Redundant reads that still ran: 2,611 of 7,269 successful reads (36%) returned text the request already held (607
  are the first re-read answered from the memory by design). Their share of model time is 631 minutes (8.8%), more than
  twice what the refusals cost.

**One live case, start to end** (`specialist_testing_4`, 17:42-17:58 JST)
1. Thinking was switched off for the rest of the stage after two replies that reasoned long before a read
   (`LONG_REASONING_BEFORE_A_READ`), so only acting tools were offered.
2. 17:42 a summary replaced the conversation.
3. 17:43-17:44 three reads of `vite.config.ts` (about 20 lines, needed for a failing `npm test`) were refused as
   "already read in this stage while reading was withheld".
4. Those three refusals reached `READ_REFUSALS_BEFORE_WITHHOLDING_THE_TOOL`: "Your file-reading tool has been withheld
   for the rest of this stage". `cat` of the same file was refused as a read; `ls` was refused.
5. The refusals then counted as "nothing new": "the files are in the project memory at the start of this conversation".
   They were not.
6. Sixteen refused calls in fifteen minutes. The stage rewrote its own test file whole twice without being able to read
   it, reached 40 of 40 calls with no answer, and began again on a fresh conversation, where the same reads ran.

**Signs across the runs**
- Stages with thinking kept off this way: 66 of 928 (7%), 25% of calls, 249 of 467 withholding refusals (53%). Refusal
  rate 7.0% of their calls against 2.1% elsewhere.
- Whole-file writes to a file whose read had just been refused: 38; in 8 the text was not held; two of those came out
  shorter (343 to 216 lines, 183 to 148). Whether code was lost was not established.
- Edits after a refused read of the same file: 122, 2 failed (1.6%), against 10 of 1,209 for all edits (0.8%). No sign.
- Hidden scores: 47 scored runs, 42 full. The 5 that lost a test had fewer refusals (mean 3.6) than the 42 (5.7). No
  sign, but the small families see a median of 1.5 refusals a run; the medium runs that carry the cost are not scored.

## 6. Overlaps and contradictions

| # | What | Evidence |
|---|---|---|
| 1 | **Precise refusals feed the imprecise rule.** A per-file refusal carries the marker `_refused_reads` counts, so three of them take the read tool whole when thinking is off (`reads_per_file = not (... acting_only ...)`). | 54 of 102 thinking-off whole read refusals had 3 or more read refusals in the conversation; live 29 of 35. |
| 2 | **The count lives in the conversation.** A summary resets `_refused_reads` and `_pointed_reads`, so the same stage flips between per-file and whole with each summary. | The live case: refused 17:45-17:58, running again 17:59. |
| 3 | **Texts that are not true.** "Use what this conversation already holds" and "the files are in the project memory" are said without a check. | 46% of whole-tool read refusals; step 5 above. |
| 4 | **Two rules for one loop.** Thinking off is handled by "same call three times running" and again by taking every looking tool (`worked_out.acting_tools_only`). The second also takes `ls`, `grep`, `glob` and `read_command_output` from a stage that needs them to fix a failing command. | 168 refusals, 39.9 minutes. |
| 5 | **Reading is punished by a rule about reasoning.** `deliberated_reads.stays_off_in` keeps thinking off for the stage after two long-reasoned reads, which then withholds reading. | 53% of withholding refusals. |
| 6 | **Five memories of "what was read".** Backend byte digests per stage; lines covered per stage; the conversation; the visit's reads while withheld; the project memory. Each has its own thresholds (2, 3, 6, 12; 3 and 8; 4 and 16; 5 and 2) and forgets at a different moment. | Section 3: several rungs fire 0-5 times in 54 runs. |
| 7 | **The same answer in three shapes.** A held file is answered with its lines (first re-read), a pointer (success), or a refusal (error), by different modules. | 607, 748 and 82 calls. |
| 8 | **A stage cannot read its own file after writing it** while reading is withheld whole; a write's result is a summary. | The live case's two blind rewrites. |
| 9 | LF.1851-1852 (a file changed by a stage alongside is read again) removes one contradiction; it is built, not deployed. | `read_after_a_change.py`. |

## 7. Proposal: a simpler design

**One rule for a read.** A read is refused only when the request about to be sent holds those lines (in the
conversation or whole in the memory), and the refusal says where. Any other read runs, inside one count per visit.
Everything else about reading follows from that:

- **Keep:** the per-file check (conversation and memory); the last-two-calls rule; the identical-call rules for any
  tool; the per-file and per-visit bounds (4 and 16) as the only bound on reads; `read_after_a_change`; the scope rule
  for suite reviews.
- **Remove:** taking the read tool whole for any reason but the last two calls or "only the answer is left"; the
  once-per-visit refusal of lines a summary removed; the looking tools going with thinking off; the backend rungs that
  no longer fire.
- **Merge:** the three shapes of "you hold this file" into one answer; the five memories into one decision function
  with one record kind; the thresholds into one table.
- **Fix the cause, not the symptom:** a summary keeps the files a stage is working on, so the re-read is not needed.

### Packages

| # | Package | Proof | Switch |
|---|---|---|---|
| 1 | **No false statements, no ratchet.** (a) A per-file refusal no longer counts toward taking the read tool whole; with thinking off the reads stay decided per file. (b) A whole-tool refusal of a read checks the request: it says "this conversation holds it" only when it does, else it names what the stage may do. (c) The stall notice names the memory only when the memory holds the files. | Tests that fail on the old code, built from the captured live sequence: three once-per-visit refusals after a summary leave reads per file; the refusal and stall texts for a file not held. Then `read_while_withheld` "withheld whole" with the thinking-off cause falls to about zero in `loop.sh effects`. | None: bug fix, always on. |
| 2 | **A re-read after a summary runs.** Lines a summary or a fitted request removed are given again, counted against the existing 4-per-file and 16-per-visit bounds; at the bound the stage is asked for its answer or its blockers. | Test: read, summary, read again runs; the fifth read of one file is refused. Measured: refusals a stage, stages that reach their call limit with no answer, active minutes against the family's five-run figure. Off if a run takes 1.5 times its minutes (the LF.1577 runaway is the risk). | `REREAD_AFTER_A_SUMMARY`, on, measured. |
| 3 | **Thinking off keeps the looking tools.** With thinking off for the stage, `ls`, `grep`, `glob`, `read_command_output` and per-file reads stay; loops are left to the same-call rule. `LONG_REASONING_BEFORE_A_READ` goes back to one reply (no stage-long off). | Test on the tool list offered. Measured: refusal rate in such stages (7.0% now, target the 2.1% of other stages) and reasoning minutes a stage (what the stage-long rule was built to cut). | `THINKING_OFF_KEEPS_LOOKING_TOOLS`, on, measured; the second half is the existing switch. |
| 4 | **Summaries keep the working files.** Every writing stage has its memory chosen again at a summary (fix stages too: `FIXERS_HOLD_WHAT_THEY_READ`, built and off); a file read twice in a visit and under about 100 lines is held whole. | Test: after a summary the request holds the file. Measured: reads of held text (36% of reads now) and summaries a stage; request size must stay inside the room. | The existing switch plus `SMALL_FILES_HELD_AFTER_A_SECOND_READ`, measured. |
| 5 | **One decision, one record.** A single `read_decision(path, lines, request)` used by `read_file`, the shell reads and the memory; one marker family; one transcript record with the rule and whether the text was held; thresholds in one table. Then delete the rungs that fired 0-5 times in 54 runs. | First step changes no behaviour: characterisation tests from real captured outputs. Each deletion is its own commit with its firing count. `loop.sh effects` gains "refused though not held" as a standing figure. | None for the refactor; each deletion is a bug-free removal, measured by the standing figure. |

Order: 1 now (it needs no measurement); 2 and 3 together in the next bundle, since they act on the same stages; 4 after
them, so its effect is seen apart; 5 last, once 1-3 have settled what remains.

A further idea, not packaged: answer a re-read of a small held file with its lines instead of a refusal. The call is
already paid and 38% of refusals lead to another refusal. It needs its own measurement.

## 8. What could not be established

- **The counterfactual.** No run has had the limits off since they were built, so the waste they prevent today is
  inferred from the cases in the code's notes, not measured.
- **Harm to the product.** No hidden score moved; the medium runs that carry the cost have no hidden tests. Whether the
  two shortened rewrites lost code, and whether refused stages gave worse answers or more blockers, was not established
  (the transcript does not tie a stage's final answer to a visit cleanly).
- **The indirect cost.** Restarts and wrong turns after a refusal are not in the minutes; the live case alone suggests
  they exceed the direct cost.
- **The live run's outcome**, and the "12%" figure as given: the transcript read shows 9.5% failed calls, or 22% when
  the 210 pointers are counted.
- **44 pointers (7%) whose file text was not found in the request.** These may be a newer version of the file than the
  one compared; not checked against the workspace, which was not opened.
