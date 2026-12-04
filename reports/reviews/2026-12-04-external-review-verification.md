# External review comments: verification (2026-12-04)

Read-only check of six review claims against the deployed code (`harness-hardening-session` at 5add9cc, harness
1af9911 / `rc-rc4`), the scored-run records (`data/bench`, 702 files, 261 with a verdict), the per-run KPI records
(`data/kpi`, 654 runs with tool calls) and the stored transcripts in the worker. Nothing was changed. Written
12-04 11:30 JST, while the first two `rc-rc4` runs were live; no run on `rc-rc4` or on the 186k slots is scored yet,
so every "fixed since" below is by code and test, not yet by a scored run.

Not run: `loop.sh audit` / `effects` (two live runs on the machine; the same figures were read from the KPI records
and transcripts directly).

## Summary

| # | Claim | Verdict | Launch (small briefs) | Best action |
|---|---|---|---|---|
| 1 | Read withholding harms stages | PARTLY: numbers are the harness's own 11-30 review (54 runs), half is fixed; one real harm remains | low on small briefs, high on medium | let a read of text the request does not hold run, within the visit bounds; turn the two built switches on for the next batch |
| 2 | Per-visit caps do not stop multi-visit runaways; no per-run ceiling | PARTLY: the mechanism is real; "no per-run ceiling" is false since L3 / LF.2016 | medium | no second ceiling; fix what a restarted stage loses, if it persists on 186k |
| 3 | 13% silent loss, 50% false alarms | TRUE (measured 14% and 53%; worse in the last 39 runs) | **high** | the false alarms come from harness checks, not reviewer findings; score `rc-rc4` first, then one verdict decision |
| 4 | No upfront brief-complexity gate | FALSE as stated: it exists, shown before start, non-blocking | medium | owner decision on blocking red briefs for invited users |
| 5 | No rate-limit test-mode contract | FALSE as stated (`CLIENT_RATE_LIMIT`, LF.1269/1894/1895); weak on the medium brief | none | after launch |
| 6 | 1 slot per server, session scope back to conversation removes ~90% of compactions and evictions | UNSUPPORTED and mostly STALE | none | reject; the owner's setting |

## 1. Read withholding

**Where the numbers come from.** 10.2% refused, 38% followed by another refusal and 46% of whole-tool refusals on
text not held are the figures of `reports/audits/2026-11-30-reading-limits-review.md` (sections 3-5), measured on 54
runs, not "the last 100". "46-60%" joins two rules (46% whole-tool, 59% once-per-visit).

**Since then.** Package 1 of that review is live and always on (LF.1860/1861): a per-file refusal no longer takes the
read tool whole, and the refusal says truthfully where the text is (`settled_answer.where_a_withheld_read_is`,
`settled_answer.py:2542`). Packages 2 and 3 are built and **off** in the worker (`REREAD_AFTER_A_SUMMARY=off`,
`THINKING_OFF_KEEPS_LOOKING_TOOLS=off`; `docker-compose.yml:114,117`); `docs/measuring.md` lists both as "not
measured: needs 2 more on and 2 more off" and no arm has run in four days.

**Measured now (last 100 KPI runs, 22,211 tool calls):** project-memory pointers 2.5%, reads refused 0.9%, reads
held back 1.3%, commands refused 0.4%; all failed calls 4.8%. About half the 11-30 rate. On the last 60 finished
transcripts (13,689 tool results): 31% of replies after a refused reply were refused again (was 38%).

**What is still true.** In those 60 runs the whole tool was withheld 227 times, 142 of them reads. **86 of the 142
(61%) were reads of text the request did not hold.** The refusal is now honest ("This conversation does not hold
the lines ... Work from what you know of the file, or say in `blockers`") but the stage still does not get the
file. 60 of the 86 left only `delete_artifact`, `edit_artifact`, `write_artifact`; 133 of the 227 were in fix
stages; 38 of 60 runs had one or more. After such a refusal the next call was an edit or a write 29 times, and 36
times the stage made no further call. That is a quality risk (a file changed by a stage that could not read it),
not only a cost.

**The opposite problem is larger.** In the 952-call run (run-5448f7dd, fullstack-reading-list, failed) the
technical lead's three re-plans took 121, 135 and 150 model requests. In them the read tool was called 202, 144 and
162 times on 14-25 files (one file 37 times) and the text was **returned** 181, 134 and 152 times. The cause is
recorded in the transcript: "The stage's opening filled 1.06-1.35 of its summary trigger", so every few calls a
summary took the reads out and they ran again (17 summary calls in the first re-plan). Limits did not stop it and
were not what hurt it; the request did not fit a 93k slot.

**Sub-claims.**
- *Enable `REREAD_AFTER_A_SUMMARY`*: valid and already the internal review's package 2. It covers only reads decided
  file by file (17 such refusals in 60 runs), not the 86 above.
- *Fix `project_memory` ranking under `CANONICAL_MEMORY`*: STALE. `project_memory._ranked` (`project_memory.py:236`)
  already puts the work's files (rank 1) before other product code (2) and the harness's own files last (4), LF.1468.
- *Technical-lead re-plans as section deltas*: the waste is real (three re-plans, about 90 of 354 active minutes),
  but the measured cause is the opening not fitting, which the 186k slots remove for small briefs (the request
  target in the live runs rose from 77,271 to 198,810; 0 summaries in their first 51 and 60 requests).

**Best solution.** One rule, from section 7 of the 11-30 review: a read is refused only when the request about to
be sent holds those lines. Concretely, extend LF.1862 to the whole-tool path: a read of lines the request does not
hold runs in every withholding state except "no tool is left, answer now", counted against the existing bounds (4
reads of one file, 16 in a visit, `reads_once_while_withheld.py:47,52`), and never counts toward the three-refusal
ratchet. Turn `REREAD_AFTER_A_SUMMARY` and `THINKING_OFF_KEEPS_LOOKING_TOOLS` on for the next batch as its arms.
**Not to do:** remove the limits (the LF.1577 runaway was 134 reads in one stage), or raise the bounds. Size: small
(one decision function, two call sites). Risk: more reads in fix stages; bounded by 4 and 16.

## 2. Per-visit caps and multi-visit runaways

**True parts.** `MODEL_CALLS_PER_STAGE = 40` (`settled_answer.py:858`) bounds one conversation; a stage that ends
there with no answer is started again on a fresh conversation (`WORKFLOW_MAX_STRUCTURED_RETRIES`, default 2,
`workflow.py:2012`), where the same reads run. Over the last 100 KPI runs, stage names that took more than 40 calls
were 89 of 2,814 (20 over 80, 4 over 120) and carried **24% of all model calls and 33% of input tokens**; the
technical lead alone 10% of calls and 13% of input (median 6 calls a run, worst 428).

**False or stale parts.**
- The 2,593- and 1,203-call runs are from 10-19 and 10-20. In the last 100 runs the median is 211 calls, the 90th
  percentile 450, eight runs over 500, one over 900 (the 952 above).
- "No per-run ceiling for local models": false. `run_fit.ENVELOPE` (`run_fit.py:60`) gives every run a budget of
  active minutes (240 green, 360 amber, 480 red), read at each sprint boundary and, since LF.2016 in `rc-rc4`,
  wherever a node hands on to a new plan (`run_fit.held_to_the_budget`, `run_fit.py:315`). The 952-call run was amber
  (360) and ran 354 minutes under the old code, where a sprint planned again never reached the check.
- Not yet shown: "whole-run budget" appears in none of the last 40 transcripts, so LF.2016 has not fired in a run.

**Best solution.** Not a second, hard call or token ceiling: on a local model minutes are the cost and are already
budgeted; a ceiling that cuts a stage in flight leaves a half-written product and trades quality for time. What is
unbounded is waste inside the budget: a restarted stage begins with nothing its stopped attempt read. If the
`rc-rc4` round on 186k slots still shows stages past 40 calls above about 10% of calls, build: a restart after a
call-limit stop opens holding the files the stopped attempt read (within the request's room) and is told what it
already tried. Size: medium. Risk: a larger opening; it must stay inside the request budget.

## 3. Release verdict accuracy

**Measured (last 212 scored runs):** delivered 155, of which 22 lost a hidden test or an edge (14%; 6 lost a hidden
test, 16 an edge only); not_deliverable 36, of which 19 passed everything (53%). The claim's 13% and 50% hold.
It is not improving: since 12-02, 5 of 24 delivered lost something and 8 of 12 not_deliverable were false alarms.
The verdict still carries signal: not_deliverable lost in 17 of 36 runs (47%) against 14% for delivered.
`delivered_with_known_defects`: 9 runs, 0 lost anything.

**Where the false alarms come from.** Under the current `completion_verdict.split`, the blocking gap in all 19 was
a harness check, none a reviewer's finding. By kind over the 212 runs (runs with the gap / runs that lost a test):

| Blocking gap | Runs | Lost | Reading |
|---|---|---|---|
| A harness probe still finds a defect | 17 | 10 (59%) | predictive; keep blocking |
| The product does not keep its interface contract | 10 | 6 (60%) | predictive; keep blocking |
| Stranger replay: the CI file's test command fails | 7 | 1 (14%) | below the 20% base rate; 6 of the last 8 false alarms |
| Stranger replay: the README names no start line | 4 | 2 | too few |
| Product changed at release; shipped advisory | 2 each | 0 | too few |

The CI row is the product's own wrong unit tests. The same fact is already a note when it arrives as "N of the
project's own unit tests still fail" (calibrated in `completion_verdict.py:104-124`: 94 runs, 23% lost) and blocks
when it arrives through the stranger replay.

**Already fixed in `rc-rc4`, unscored:** LF.2012, 2014, 2015, 2022, 2023 (the release set-aside finds and marks such
tests, so the CI step passes and the note names them), LF.2021 (a contract example against the brief's own rule),
LF.2025 (no start line on three page packs), LF.2026 (a review on a diff cut before the code). These answer 7 of
the last 8 false alarms by cause. The six hidden-test silent losses are two families, wordstats-cli and web-todo
(LF.2024, LF.2027; LF.2027 is a prompt rule, so only a run shows it).

**The recommendation (a blocking review finding must carry a runnable check).** Right in principle and partly built:
`graph/confirmed_findings.py` does it for the QA lead's suite findings and the architecture reviewer's
specification findings, in thorough delivery (`suite_gate.py:315`, `design_gate.py:499`). But it would not have
changed one of the 19 false alarms. Its value is run time (sprints held on unproven findings) and the nine
"known defects" verdicts, none of which lost a test. Not a launch item.

**Best solution.**
1. Score the `rc-rc4` round before building anything here; the fixes above target the exact causes.
2. If a CI-test false alarm recurs: a CI test command that fails beside a locked suite passing in full and a
   product that starts gives `delivered_with_known_defects`, naming the failing unit tests, not `not_deliverable`.
   This changes what a verdict means, so it is the owner's call.
3. Make the table above a standing audit figure (precision per blocking kind), so a kind that stops predicting is
   seen at once. Size: small.
**Not to do:** demote probe or contract gaps (they predict), or add a reviewer-check schema before launch.

## 4. Brief-complexity gate

Exists (launch plan L3): `run_fit.assess` is called by the brief preview before a run starts
(`server/runs.py:418`), the page shows the warning and the budget (`CriteriaPreview.tsx:79`), a red brief carries
the notice in its first message and final report, and the budget above applies. Blocking is `FIT_CHECK_BLOCKS`,
**off** in the worker. Computed on the 23 benchmark briefs: 12 green, 11 amber (8 experimental stacks, 3 with no
interface section), none red.

Weak point: a brief written in prose measures `criteria: 0` and is amber only for having no interface section
(csvsum-cli, expenses-api, fullstack-reading-list). Its size is not measured at all; fullstack-reading-list failed
both of its last runs (6/10 and 0/10).

Enough for the benchmark loop. For invited users, a red brief has failed 5 of 5 times after one to two days, so a
warning a user can scroll past is thin. Options: block red for non-operator accounts, or require an explicit
confirmation naming the expected partial delivery. Not `FIT_CHECK_BLOCKS=on` globally: it would stop the owner's
own medium measuring. Size: small. Owner decision.

## 5. Rate-limit test mode

A contract exists: `acceptance/client_limits.py` reads the specification's limits and the suite's calls before the
lock, declines a limit the brief never asked for, and otherwise passes `CLIENT_RATE_LIMIT` (at least 1,000) to every
test command (LF.1269); writers are told to sign in once and share credentials (LF.1894); 429s on earlier passing
tests are held as a dispute, not sent to fixers (LF.1895). It did not save the 12-01 medium run: one variable for
several limits, and the brief itself asked for a registration limit of 5.

No small brief mentions a limit (0 of 23 `brief.md`). In the last 110 transcripts only the owner's medium run shows
product 429s. After launch, with the medium work: one variable per limit and a reset between files, stated in the
contract before tests are written (already the 12-01 review's own note).

## 6. One slot per server, session scope back to `conversation`

Measured over the last 100 KPI runs (767M input tokens, 34% uncached): evicted cache breaks 4.0% of calls and
**3.7% of input tokens**; history rewritten by a summary 6.6% of calls and 4.4% of input. Removing 90% of both
would save about 7% of input tokens. Nothing in the data supports "~90%", and slot count cannot remove compactions
at all: they follow the harness window, which doubled today. Evictions were 0.0% before the shared endpoint and
about 4% since, so they are a cost of the balancer, a small one.

Against it: `conversation` scope measured 214-656 s waits with one server idle (LF.1576, `session_header.py:17-20`);
one slot per server halves the four parallel requests that two runs in parallel mode use; `request` scope is the
owner's `.env` value. `conversation` scope already gives one-shot calls and fan-out parts their own sessions, so
"conversation for multi-turn stages" is simply the code default. Reject. If the owner wants it measured, leaving
`MODEL_SESSION_SCOPE` unset lets the diagnosis choose by throughput (DX.6).

## The two bugs with another builder

- `module_exports` cut: `package_exports._fitted` cuts the list at 4,000 characters and says so
  (`package_exports.py:227`). The tool was called once in the last 60 runs, so its effect on scores is small.
- `grep`: the tool is literal with two fallbacks (`workspace_backend.py:1505`). In the last 60 runs, 266 calls, 0
  errors other than withholding, 26 "no matches", all on plain patterns. A regex fault was not reproduced from run
  data; left to the builder.

## Implementation order

**Now, as one bundle at the next run boundary (not into the live `rc-rc4` batch):**
1. *A read of text the request does not hold runs, within the visit bounds, in every withholding state but "answer
   now".* Test, from the captured sequence (a fix stage, a summary, only writing tools left, a read of a file not
   held): the lines come back; a read of held text is still refused and says where; the fifth read of one file and
   the seventeenth of a visit ask for the answer or the blockers; the refusal count does not move. Must fail on the
   old code.
2. *`REREAD_AFTER_A_SUMMARY` and `THINKING_OFF_KEEPS_LOOKING_TOOLS` on* for the next batch, each off again if a
   family's active minutes pass 1.5 times its five-run figure (the review's own stop rule). No build.
3. *Two standing audit figures:* reads refused though not held, and precision per blocking gap kind. Test: on a
   stored transcript and a stored bench set the figures equal the ones in this report.

**After the `rc-rc4` round is scored, only if the figure persists:**
4. A restarted stage holds what its stopped attempt read (claim 2). Test: the second opening holds those files and
   the first read of one is answered as held.
5. The CI-test verdict change (claim 3, item 2), after the owner decides.

**After launch:** re-plans as deltas; per-limit test-mode variables and reset; findings as checks for code,
security and milestone review; packages 4 and 5 of the reading-limits review.

**Reject:** a hard per-run call or token ceiling; one slot per server or a forced session scope; a memory ranking
change (done, LF.1468); `FIT_CHECK_BLOCKS` on for every run; treating reviewer checks as the false-alarm fix.

**Owner decisions:**
- A red brief from an invited user: block, confirm, or warn as now.
- Own unit tests failing beside a green locked suite: `not_deliverable` (now) or `delivered_with_known_defects`.
- Session scope and slots: none needed; stated only because the review asked.

## Not established

- Any effect of `rc-rc4` or the 186k slots on scores: no scored run yet.
- Whether the 40-call limit holds inside one conversation when summaries run: lead openings showed 55-73 requests
  between two range choices, but openings were rebuilt in between (request-budget records), so these are probably
  several conversations. Worth one check by whoever builds item 4.
- Whether the 29 edits and writes made after a refused read of unheld text damaged a file: not opened.
- `docs/STATE.md` "Models" row still says 93k per slot; the "Phase" row has the new figure.
