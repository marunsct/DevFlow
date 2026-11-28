# Deep review of the harness, 2026-11-29

Read-only review for the owner. Nothing was started, paused, deployed or changed. Times are JST.

Evidence base:
- **Scored results:** the 42 own-brief runs on Qwen 3.6 scored since 11-24 (`data/bench`, `data/kpi/ledger.csv`).
- **Transcripts:** the 13 runs scored between 11-27 16:48 and 11-28 06:24, streamed in the worker (1,489 wall minutes,
  3,168 model calls). Run ids, short: 2130eb52, 5f90ad7f, 45ded0b4, e4e5c8a4, a753551e, 31be509b, 1fb341dc, 04f7203e,
  13fdcebf, 55a9cdbb, 48e11408, 55aade33, 250d21ef.
- **Mutation results:** 103 files in `data/bench/mutation` since 11-20.
- **The served model's kept diagnosis:** `data/model-fitness/Qwen3.6-35B-A3B-UD-IQ4_NL.gguf.json`.

The 13 transcript runs were mixed-version (18 fix batches went in under them), so every count below describes the
period, not one harness version. Where a later fix already answers a finding, it is said.

## 1. Summary

Hidden scores are no longer the problem: 38 of 42 runs scored full hidden marks. The cost is now rework and wasted
capacity, and the harness's own evidence being wrong about a right product.

1. **Fixing is where the time goes, and most of it buys nothing.** Fix stages take 35% of model time. Of the fix
   visits that could be traced to an outcome, 14% of the model minutes ended in an accepted fix; 55% ended "its own
   tests still fail", 13% reverted, 13% unverified. A third or later attempt at the same defect fixed 0 of 11.
2. **A built mechanism for exactly that case cannot fire.** `CANDIDATE_FIXES_WHEN_STUCK` is on and fired in 0 of 18
   runs. Its room is the run's cap (2) less every run's calls in flight, so with a second run live it almost never
   reaches the two candidates it needs.
3. **Half the model capacity is idle.** A run has one request in flight 71% of the time, none 20%, two or more 9%.
   Two runs use about 1.8 of 4 slots. The server measured 276 tokens a second at 2 at once and 406 at 4.
4. **A third of a run passes before any product code exists** (32% of wall): design 11%, suite writing and planning
   18%. Suite repairs cost 1.65 times the suite's first writing.
5. **The verdict is wrong about a right product in a quarter of cases.** 9 of the 38 full-score runs were not plainly
   "delivered" (6 not deliverable). In the last 15 runs, 3 of the 4 bad verdicts were harness faults.
6. **The release gap list is mostly noise.** A mean of 11.6 gaps a run. 39% of them were "the specification says
   opposite things" findings; all 31 sampled were false. LF.1633 (11-28) removes most, not all.
7. **The mutation score often rests on very few mutants.** A mutant that breaks everything is left out of the score
   (134 of 1,013). On Rust that is 46 of 59, so five runs' scores rest on 13 mutants; the newest reports 1.0 from 2.

The ranked list is in section 3, the work packages for parallel builders in section 4, the owner's decisions in
section 5.

## 2. Measurements

### 2.1 Outcomes, 42 Qwen runs since 11-24

| Measure | Count |
|---|---|
| Hidden tests full | 38 of 42 (misses: Rust 0/9 twice, wordstats-cli 6/8 twice) |
| Verdict | 31 delivered, 6 not deliverable, 2 delivered with cuts, 2 failed, 1 known defects |
| Full hidden score but not plainly delivered | 9 of 38 |
| Sprint accepted at an escalation | 14 runs; median 119 active minutes against 65 for the others |
| Sprint planned again twice or more | 20 of 39 |
| Locked tests reclassified under dispute | 8 runs |
| Suite locked with a finding open | 7 runs |
| Defects raised / fixed / reverted | 250 / 86 / 36, over 239 fix stages |
| Release gaps a run | mean 11.6, median 11, most 23 |
| False acceptances | 2 (both wordstats-cli, "The 3", since fixed) |

Active minutes by the number of lead plans (median): none 35, one 67, two 97, three or more 140.

Spread inside one family is the real time problem: notes-api-csharp 35, 64 and 189 minutes; fullstack-bookmarks 65 to
326; tasks-api 86 to 182.

Why the last 15 runs (11-27 16:48 on) were not plainly delivered:

| Run | Verdict | Cause | Whose fault |
|---|---|---|---|
| fullstack-bookmarks 17 (a753551e) | not deliverable, 8/8 | three locked tests no right product could pass | harness (LF.1614-1618) |
| notes-api-java 13 (e4e5c8a4) | not deliverable, 9/9 | product did not start for six rounds; a 500 on a bad id | product, and the pack |
| notes-api-rust 5 (1fb341dc) | failed, 0/9 | a stale binary was started after the package was renamed | harness (LF.1628-1630) |
| web-todo-react 10 (250d21ef) | known defects, 10/10 | a review finding read from the diff alone, false | harness (LF.1645-1647) |

### 2.2 Where the time went, 13 runs

| | Minutes | Share of wall |
|---|---|---|
| Wall | 1,489 | |
| A model call in flight | 1,191 | 80% |
| A tool in flight, no model call | 53 | 4% |
| Neither (the harness's own measuring, mostly) | 248 | 17% |

Requests in flight at once, per run: none 298 min (20%), one 1,063 (71%), two 96 (6%), three or more 32 (2%).

Model minutes by stage family (1,371 summed):

| Stage family | Model min | Share | Calls |
|---|---|---|---|
| defect_fix | 477 | 35% | 902 |
| acceptance_author (first writing 63, repairs 104) | 167 | 12% | 475 |
| specialists (builders) | 167 | 12% | 734 |
| principal_architect | 129 | 9% | 141 |
| technical_lead | 115 | 8% | 259 |
| acceptance_review | 51 | 4% | 93 |
| architecture_review | 49 | 4% | 78 |
| scrum_master | 47 | 3% | 66 |
| security_review | 37 | 3% | 33 |
| milestone_review | 34 | 2% | 35 |
| drafting | 33 | 2% | 151 |
| everything else | 65 | 5% | |

Order of a run: 32% of wall (464 of 1,447 min) passes before the first product file is drafted. Design takes 160
min, suite writing and planning up to the first draft 262 min, the first build 95 min. The remaining 60% is fixing,
measuring, planning again and reviewing.

Reasoning is 48-73% of output tokens per run (61% median); the prompt cache serves 43-67% of input.

### 2.3 Fixing

Fix visits traced to an outcome (97 visits, 313 model minutes, 13 runs):

| Outcome | Visits | Model min | Share | Calls a visit |
|---|---|---|---|---|
| Left open ("its own tests still fail") | 36 | 173 | 55% | 9.9 |
| Fixed | 28 | 43 | 14% | 4.5 |
| Unverified ("nothing the harness measures shows it gone") | 13 | 42 | 13% | 7.4 |
| Reverted | 15 | 41 | 13% | 7.2 |
| Closed by measurement | 5 | 14 | 4% | 7.4 |

A visit that fixes is short (1.5 min); one that fails runs to its call budget (4.8 min).

Fix rate by attempt at the same defect: first 23 of 63 (37%), second 5 of 19 (26%), third or later 0 of 11.

By where the defect came from:

| Source | Defects | Fixed | Left open | Reverted | Times shown to a fixer |
|---|---|---|---|---|---|
| Unit tests (test round) | 26 | 10 | 14 | 0 | 19 |
| Acceptance suite | 22 | 7 | 13 | 5 | 64 |
| Page check | 13 | 3 | 5 | 0 | 26 |
| Mutation | 12 | 3 | 0 (9 closed by measurement) | 4 | 16 |
| Language service | 5 | 3 | 2 | 4 | 20 |
| Foundation smoke | 2 | 1 | 1 | 2 | 17 |

Mutation defects took at least 42 model minutes (10 visits alone, more in mixed visits) for 3 fixes and 4 reverts.

### 2.4 Idle time

The 20% with no request in flight is the harness measuring between model stages. By the stages on either side:
between two fix stages 81 min, fix to lead 16, security review to milestone review 11, fix to advice review 10,
drafting to the first fix 10, builder to fix 17. The transcript does not record which step (unit run, acceptance run,
smoke, mutation probe, page check) takes how long, so the split cannot be measured today. One run, notes-api-csharp 17,
lost 65 of 194 minutes this way (8 gaps of 3-5 minutes each).

### 2.5 Capacity

The diagnosis measured total throughput at 1 to 4 requests at once: 138, 276, 319, 406 tokens a second. Its rule
(`speed_profile.cap_from`) stops at the first step that gains under 1.3 times, so it stopped at 3 (1.15 times) and
set the cap to 2, although 4 gives 1.47 times the throughput of 2. With two runs live a cap of 2 each is right. With
one run live it leaves half the server unused.

Two runs use about 1.8 slots, so about 250-276 of the 406 tokens a second available. The most parallelism can add is
therefore about 1.5 times the output, not 2 times, because the two slots of each server share a GPU.

### 2.6 Release gaps, 42 runs (489 gaps)

| Gap class | Runs | Gaps |
|---|---|---|
| "The specification says opposite things on ..." | 27 | 192 |
| A contract line "not checked at release ... the probe sends none" | 29 | 35+ |
| A design escalation left something open | 23 | |
| Mutation survivor | 17 | 30 |
| Sprint accepted at an escalation | 14 | |
| No review read the product's code (answered by LF.1644) | 11 | |
| Unit tests set aside or shipped failing | 8 | |
| Suite locked with a finding open | 7 | |

Precision of the "opposite things" check: 31 findings sampled at random from the 192, all 31 false. The two
statements agree ("No character limit is imposed" against "No maximum character limit"), or speak of different things
("GET /notes: no request body" against a POST's body). Replayed on today's code, 13 of 228 stored findings still
fire; the 8 read were all false ("no external network access is possible" against "preventing external network
access"). After LF.1633 the two newest runs show 1 and 0 such gaps, so the volume is down about tenfold, on 2 runs.
Three product reviews of 11-27/28 took these findings as true and recommended settling them; that advice rested on
false findings.

### 2.7 Mutation probe, 103 runs since 11-20

| | Mutants |
|---|---|
| Tried | 1,013 |
| Caught | 712 |
| Of those, everything failed (inconclusive, left out of the score) | 134 |
| Caught by a specific test | 578 (0.57 of tried, 0.66 of conclusive) |

The reported score is the specific kills over the conclusive mutants, so it is not inflated, but its base can be
tiny. Conclusive mutants of those tried: Rust 13 of 59 (score 0.62 over five runs), Java 65 of 89, Go 108 of 132,
PHP 71 of 84; the other families lose 6 or fewer. The newest Rust run reports 1.0 from 2 conclusive mutants of 11.
Neither the review nor the STATE line prints the base. Weak suites that are real: tasks-api 0.50 over 9 runs (94
mutants, 4 inconclusive), web-todo-react 0.43 over 6.

### 2.8 Built but not firing, or not measurable

| Mechanism | Evidence | Reading |
|---|---|---|
| `CANDIDATE_FIXES_WHEN_STUCK` | on in 18 runs, fired 0; 30 second-or-later attempts in 13 runs | cannot fire (item 1) |
| The re-planning lead holding what it read (LF.1289) | 3 of 13 runs: 47-72 lead calls, one file read 10-13 times, one folder listed 12 times, 52 model min | not holding; cause unverified |
| `UNIT_TEST_FIX_BY_FAILURE`, `REVIEWS_HOLD_THE_CHANGE_AND_ITS_USES` | fired 0 of 18 | unverified: no firing or no signal |
| `SPRINT_TIME_BUDGET`, `NEAR_GREEN_REPAIR_TO_ROUND` | fired 0 of 161 | rare by design; unverified |
| The switch register | 112 rows, about 90 "not measured: needs off runs" | off arms are not being run (section 5) |

### 2.9 Where the point fixes collect (commits since 11-15, of 1,035)

`graph/workflow.py` 76 (11,104 lines), `switches.py` 59, `graph/acceptance_nodes.py` 58 (3,404 lines),
`observability/provenance.py` 55, `observability/switch_firing.py` 47, `graph/nodes/fixes.py` 36, `tools/sandbox.py`
35, `acceptance/suite.py` 30 (6,781 lines), `stacks/packs/rust_axum_api.py` 26. Every switch change edits three
registry files, which is where parallel builders will collide.

## 3. Improvements, ranked

Sizes: S under a day, M a few days. "Switch" means off-rule and measurement as in `docs/improvement-plan.md`.

### 1. Stuck-defect candidates that can fire
- **Evidence:** fired 0 of 18 on-runs. `candidate_fixes_when_stuck.idle_slots` is `concurrent_requests()` (the run's
  cap, 2) less `call_gate.in_flight()` (every run's calls). The other run has a call in flight 80% of the time, so
  the room is 1 and `width` returns 0. Meanwhile third-or-later attempts fixed 0 of 11.
- **Change:** room is the server's slots less the calls in flight on that server (`call_gate.in_flight_on`), not the
  run's cap less all runs' calls.
- **Gain:** the mechanism runs at all; it then uses slots that are idle. Its effect on the fix rate is unmeasured.
- **Risk:** low; more requests on the server while candidates run, so the other run's calls slow by up to a quarter.
- **Size:** S. **Files:** `src/app/graph/candidate_fixes_when_stuck.py`, `src/app/models/call_gate.py`.
- **Test:** with a cap of 2, 4 slots and one other run's call in flight, `width` gives 2 (fails on old code: 0).
- **Switch:** the existing one; a bug fix inside it. Watch the `candidate_fixes` record in the next runs.

### 2. No third attempt without something new
- **Evidence:** attempts 3 and later: 0 fixed of 11 (thin; the plan's older figure is 11%). Failed visits cost 4.8
  model minutes each.
- **Change:** a defect's third attempt is sent only when something new is in hand: a recurring-cause diagnosis,
  a kept candidate, a lookup result, or a failure text that changed. Otherwise it is left open with that reason,
  and goes to the dispute check where it names a locked test.
- **Gain:** about 5 minutes for each skipped visit; about 1 visit a run on these numbers.
- **Risk:** a criterion a third try would have fixed. So a switch.
- **Size:** S-M. **Files:** `src/app/graph/nodes/fixes.py`, `src/app/graph/nodes/triage.py`.
- **Test:** a defect with two failed attempts and nothing new is not sent; with a new diagnosis it is.
- **Switch:** yes, new (`THIRD_ATTEMPT_NEEDS_SOMETHING_NEW`), measured on fix minutes and criteria left open.

### 3. Two candidates on a first try, in the idle slot
- **Evidence:** first attempts fix 37% (23 of 63); a run uses 0.9 of its 2 slots. Plan 3.4 lists this as
  `FIRST_TRY_CANDIDATES`, never built.
- **Change:** where the defect's files are localised, ask a one-call rewrite beside the fixer's loop and keep
  whichever passes the defect's tests and the regression set first.
- **Gain:** unknown until measured; if the two were independent the first-try rate would go from 37% to about 60%.
  They are not independent, so expect less.
- **Risk:** tokens, and slower calls for the other run. No quality risk: both are held to the same tests.
- **Size:** M. **Files:** `src/app/graph/rewritten_fixes.py`, `src/app/graph/nodes/fixes.py` (after items 1 and 2).
- **Test:** a first attempt with localised files asks two; the one that fails its tests is put back.
- **Switch:** yes.

### 4. Record what the harness measures, step by step
- **Evidence:** 248 idle minutes of 1,489 with no record of what ran; one run lost 65 of 194 minutes.
- **Change:** one transcript record per harness step (unit run, acceptance run, smoke, mutation probe, page check,
  release probes, revert) with its seconds; `run_timing.py` prints idle time by step.
- **Gain:** none by itself; it decides item 9 and shows a slow runner at once.
- **Risk:** none. **Size:** S.
- **Files:** a new `src/app/observability/harness_steps.py`, call sites in `src/app/acceptance/suite.py`,
  `scripts/loop/run_timing.py`.
- **Test:** a test round writes one record per step it ran. No switch.

### 5. A mutation score that says what it rests on
- **Evidence:** section 2.7. Rust's scores rest on 13 conclusive mutants of 59; 134 of 1,013 mutants measured nothing.
- **Change:** a mutant that breaks the build or the start is replaced by another draw until the wanted number are
  conclusive (bounded); the score is always printed with its conclusive count, in the review and STATE lines too.
- **Gain:** a true test-strength number for compiled stacks; today's low scores (tasks-api, web-todo-react) can be
  told from thin ones.
- **Risk:** the probe takes longer on compiled stacks; bound the redraws.
- **Size:** S-M. **Files:** `scripts/bench/mutate.py`, `src/app/acceptance/mutation.py`, `scripts/loop/kpi_ledger.py`.
- **Test:** a suite where 3 of 4 mutants break the build still yields the wanted conclusive count. No switch.

### 6. The contradiction check held to its real findings
- **Evidence:** section 2.6. 0 true of 31 sampled; 13 of 228 still fire, 8 of 8 read false.
- **Change:** the 228 stored pairs become a labelled corpus the suite replays; "preventing X", "prevents X" and
  "disabling X" count as denials. Then, if the corpus still shows no true finding, a candidate pair is confirmed by
  one short model call before it becomes an open point.
- **Gain:** fewer false design escalations (23 of 42 runs had one) and a gap list a person can read. Matters most in
  thorough mode, where each such finding must be resolved before development.
- **Risk:** a true contradiction missed. None was seen in the sample.
- **Size:** S for the corpus and patterns; S more for the confirming call.
- **Files:** `src/app/graph/design_revision_cross_checked.py`, `src/app/graph/one_design_review.py`, a fixture file.
- **Test:** the corpus replay finds none of the labelled-false pairs. No switch (a precision fix).

### 7. A start that runs what was just built, for every pack
- **Evidence:** notes-api-rust 5 scored 0/9 on a stale binary; LF.1628 fixed the axum pack only. The review names
  the Rust Dockerfile and the Java and Node packs with a fixed build output path as open to the same fault.
- **Change:** each pack states its build output; before a start is measured the harness checks the output is newer
  than the sources, and rebuilds or fails with that reason.
- **Gain:** closes a class that costs a whole run when it happens (1 in the last 15).
- **Risk:** low. **Size:** M.
- **Files:** `src/app/stacks/packs/_service.py`, the compiled packs, `src/app/stacks/contract.py`.
- **Test:** a renamed package with an old binary left behind is refused. No switch. Run `verify_packs` after.

### 8. The release probe sends the body it already holds
- **Evidence:** 29 of 42 runs list "a write that succeeds only with a body; the probe sends none" as a gap.
  `bodies_for_the_probes` already exists for the other probes.
- **Change:** the create line is asked with that body; a line the locked suite covers is not listed as unchecked.
- **Gain:** one fewer standing gap in most runs; a real check of the create line at release.
- **Risk:** low. **Size:** S. **Files:** `src/app/acceptance/interface_contract.py`.
- **Test:** a contract with one create line and a known body yields no "not checked" gap. No switch.

### 9. Suite parts written side by side; the test round's runs side by side
- **Evidence:** suite parts run one after another (4.5-9.5 min for 2-3 parts in three runs read); a run has an idle
  slot 91% of the time. For the test round there is no evidence yet (item 4 gives it).
- **Change:** the first part writes the shared files; the rest are written at once, each in its own conversation
  (LF.1604-1605 already keep them apart). Later, if item 4 shows it, unit and acceptance runs at once.
- **Gain:** 2-4 minutes a small run; more on a medium brief with many parts.
- **Risk:** two parts adding the same helper. The parts' write guard must hold shared files after part one.
- **Size:** M. **Files:** `src/app/graph/acceptance_nodes.py`, `src/app/graph/suite_by_file.py` (after item 4).
- **Test:** three parts: the second and third overlap in time and neither writes a shared file.
- **Switch:** yes (`SUITE_PARTS_AT_ONCE`).

### 10. The cap follows how many runs are live
- **Evidence:** section 2.5: 406 tokens a second at 4 against 276 at 2; `cap_from` stops at 3.
- **Change:** `cap_from` reads every step, not the first shortfall; the wave is the larger of the measured cap and
  the slots divided by the live runs.
- **Gain:** only when one run is live, which the loop rarely allows. Small today.
- **Risk:** low. **Size:** S. **Files:** `src/app/models/speed_profile.py`.
- **Test:** 138, 276, 319, 406 gives 4 for one run and 2 for two. The owner's own setting still wins.

### 11. One declaration per switch
- **Evidence:** section 2.9: three registry files change with every switch (59, 55 and 47 commits in two weeks).
- **Change:** each switch's module declares its name, group, default and firing words; the three registries read
  the declarations.
- **Gain:** parallel builders stop colliding; a switch without a firing signal fails a test.
- **Risk:** a wide mechanical change. **Size:** M.
- **Files:** `src/app/switches.py`, `src/app/observability/provenance.py`, `src/app/observability/switch_firing.py`.
- **Test:** every switch in the register has a declaration and a firing signal. Build it first or last, never beside
  another switch package.

### 12. A verdict-precision number in the ledger
- **Evidence:** 9 of 38 full-score runs were not plainly delivered; nothing tracks it.
- **Change:** `kpi_ledger.py` and `gap_precision.py` report, per period, full-hidden runs by verdict and the gap
  classes behind each bad verdict.
- **Gain:** the next review reads it instead of rebuilding it. **Risk:** none. **Size:** S.
- **Files:** `scripts/loop/kpi_ledger.py`, `scripts/loop/gap_precision.py`. No switch.

### To check before building anything (evidence thin)
- **The lead's repeated reads.** 3 of 13 runs, 52 model minutes. A fix that keeps a stage's reads across a history
  summary was being built on 11-27 (web-todo 7 review). Check the lead in the next two runs; build only if it repeats.
- **Suite repairs.** 104 model minutes against 63 for first writing. The 11-20 suite-repair review's items 8-10 are
  still "to build" in the plan. This subsystem (`acceptance_nodes.py`, `suite.py`: 88 commits in two weeks) is due
  the design look, but I did not trace what sends each suite back, so no item is ranked here.
- **Mutation defects in the fix round.** 42+ model minutes for 3 fixes. `MUTATION_GAPS_BUNDLED` is built and off;
  one on-arm on tasks-api would settle it.
- **Starting the suite before the design is final, or building beside the suite.** The largest serial block (262
  minutes before the first draft), but both orders protect the suite from being fitted to the product. Not proposed.

## 4. Work packages for parallel builders

Each package keeps to its own files. None touches `graph/workflow.py`.

| Package | Items | Files | Order |
|---|---|---|---|
| A. Fix capacity | 1, then 2, then 3 | `graph/candidate_fixes_when_stuck.py`, `models/call_gate.py`, `graph/nodes/fixes.py`, `graph/nodes/triage.py`, `graph/rewritten_fixes.py` | one builder, in that order |
| B. Harness step timing | 4 | new `observability/harness_steps.py`, `acceptance/suite.py`, `scripts/loop/run_timing.py` | parallel |
| C. Mutation score | 5 | `scripts/bench/mutate.py`, `acceptance/mutation.py`, `scripts/loop/kpi_ledger.py` | parallel |
| D. Contradiction check | 6 | `graph/design_revision_cross_checked.py`, `graph/one_design_review.py`, fixtures | parallel |
| E. Built is what starts | 7 | `stacks/packs/*`, `stacks/contract.py` | parallel; `verify_packs` after deploy |
| F. Release probe body | 8 | `acceptance/interface_contract.py` | parallel |
| G. Cap by live runs | 10 | `models/speed_profile.py` | parallel |
| H. Suite parts at once | 9 | `graph/acceptance_nodes.py`, `graph/suite_by_file.py` | after B is merged and has two runs of data |
| I. Switch declarations | 11 | `switches.py`, `observability/provenance.py`, `observability/switch_firing.py` | alone: before the others start, or after all are merged |
| J. Verdict precision | 12 | `scripts/loop/gap_precision.py` | after C (both edit `kpi_ledger.py`) |

Packages A (items 2, 3) and H add switches, so each adds lines to the three registry files; merge those by hand, or
run package I first. One suite run and one deploy for the bundle, at a run boundary.

## 5. For the owner to decide

1. **A third run at once.** The server gives 319 tokens a second at 3 requests and 406 at 4, against 276 at 2; two
   runs use about 1.8 slots. A third run should add roughly 15-20% more finished runs a day and slow each run's calls
   by up to a quarter when all are busy. It is your "at most 2 runs" setting.
2. **`REVIEWS_WITHOUT_REASONING`.** The register reads hidden 0.90 on (166 runs) against 0.98 off (146), minutes 99
   against 88. The on-runs are later and include harder families, so this is not a clean pair. The plan already says
   "likely turn off". Choose: off now, or one frozen pair first.
3. **The switch register.** 112 rows, about 90 waiting for off runs that are not being run. Choose: one frozen
   Measure batch that turns off a whole group at a time, or retire the off-arm rule for switches that fire and cost
   nothing, and keep it only for the quality-risk ones.
Already waiting on you and unchanged by this review: two 182K slots against four 93K (PF.1), the hosted-model key,
`NEAR_GREEN_REPLANNED_ONCE` off by default, Rust routing.

## 6. What this review did not establish

- Per-step cost of the harness's measuring (no record exists; item 4).
- Whether a second candidate raises the fix rate (items 1 and 3 are bets on idle capacity, to be measured).
- Why suites are sent back, and why the lead re-reads.
- The "third attempt fixes nothing" figure rests on 11 attempts.
- All 13 transcript runs were mixed-version; fixes LF.1604-1652 may already have moved some counts.
