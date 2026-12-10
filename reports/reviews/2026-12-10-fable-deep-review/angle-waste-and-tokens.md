# Waste and token economics on harness 15fb1e8 (Fable deep review, 2026-12-10)

Scope: the 15 scored runs in `ledger-15fb1e8.csv` (8 families, all fast delivery, linear execution mode, local
Qwen, two runs live at a time on 4 slots). Sources: the ledger, each run's `bench.json`, and the 15 full
transcripts copied read-only from `langchain-worker-1:/app/data/transcripts/` (2,122 answered model calls,
1,862 timed harness steps). Nothing was run, changed or scored.

## 1. The answer in six lines

1. **The spend is in generation, not in prompts.** Output tokens set about 82% of model time; uncached prompt
   tokens about 18%. Reasoning alone is about **51% of all model time** (643 of 1,269 model-minutes).
2. **About half of every run is second passes.** First-pass work (intake, advice, first specification, one design
   review, first suite, plan, build, first reviews) is about 640 model-minutes; revisions, send-backs, fixes,
   re-plans and repeat reviews are about 630.
3. **Writing the product is 5% of the run.** Build: 68 of 1,269 model-minutes (1 to 5 minutes a run, except two
   runs at 14). The specification (23%), the acceptance suite (24% + 4% review) and fixing (16%) are the run.
4. **The first build already passes the locked suite in 8 of 15 runs**, and fails one criterion in 3 more. Only
   17 of the 208 fix-minutes (8%) went to a failing locked suite; 71% went to the product's own unit tests and to
   mutants no unit test notices.
5. **Prompt-cache misses are second-order**: every avoidable miss together (evicted, opening changed, history
   rewritten, tools changed) is 14.3M tokens, about 104 minutes, 8% of wall time, as an upper bound.
6. **Classic agent waste is small here**: 0 replies lost to length, 0 invalid tool calls, 3 model errors, tool
   failures 0-5%, redundant reads 0-20% (mean 6%), identical calls 0-5%, review-gate wait 0, idle 2.4%.

All 15 runs passed every hidden test (130/130) and every quality test (99/99); so the question for this batch is
only how cheaply the same result can be had. Nothing below shows that any second pass was needed for a hidden
test, and nothing shows it was not: section 6 names the zero-cost replay that would settle it.

## 2. Totals and unit costs

| | 15 runs | per run (mean) |
|---|---|---|
| Wall clock | 1,267 min | 84.5 min (37 to 174) |
| Model calls | 2,122 | 141 |
| Input tokens | 80.0M (47.5M cached, 32.4M uncached; 59% cached) | 5.33M |
| Output tokens | 6.06M (about 63% of output characters are reasoning) | 404k |
| Tool calls | 1,799 in the ledger | 120 |
| Delivered | 130 hidden + 99 quality tests, 221 accepted criteria, about 5,600 product source lines | |
| Also written | 10,474 lines of unit tests, 9,387 lines of acceptance tests, 382 locked tests, 15 specifications of 10,800-27,300 words | |

| Unit cost | Value |
|---|---|
| Per hidden or quality test passed | 5.5 min, 349k input tokens (142k uncached), 26.5k output tokens |
| Per accepted criterion | 5.7 min, 362k input, 27.4k output |
| Per product source line | about 13 s, 14,000 input tokens, 1,080 output tokens |
| Price equivalent, illustrative only ($1 / $0.10 cached / $5 per million tokens; not the owner's price list) | $4.50 a run, $0.29 a hidden or quality test |

### By family

| Family (runs) | Min/run | Spread | Input/run | Output/run | Min per hidden+quality test | Min per criterion |
|---|---|---|---|---|---|---|
| tasks-api (2) | 137 | 101-174 | 7.9M | 593k | 8.1 | 8.6 |
| fullstack-bookmarks-py (1 in the pack) | 122 | - | 8.9M | 496k | 8.2 | 6.8 |
| csvsum-cli (2) | 98 | 93-103 | 6.9M | 524k | 6.6 | 13.1 |
| notes-api-js (2) | 92 | 77-107 | 4.7M | 459k | 5.4 | 5.1 |
| notes-api (2) | 82 | 68-96 | 5.1M | 360k | 4.8 | 4.6 |
| wordstats-cli (2) | 60 | 59-61 | 3.9M | 328k | 4.3 | 4.6 |
| shortlinks-api (2) | 57 | 55-59 | 3.5M | 272k | 4.7 | 3.2 |
| textkit-lib (2) | 46 | 37-54 | 3.5M | 248k | 3.1 | 4.2 |

The spread inside a family is second passes, not the brief: tasks-api 174 against 101 minutes is 68 against 16
minutes of suite authoring; csvsum-cli spends 13 minutes a criterion because its 6-9 criteria got 27-32 locked
tests and a 16-25 minute specification revision.

### Small against larger briefs

Every benchmark brief is 212-397 words, so this batch has no large brief. The only larger evidence is the full
ledger's rows with no benchmark (the owner's medium runs): 426 min / 42M input, 524 min / 84M input, and
1,449 min / 160M input / 2,593 calls, against 85 min / 5.3M here; the 12-01 medium run ended failed with 4 of 17
criteria proven (`reports/product-reviews/2026-12-01-medium-run.md`). Cost grows 8 to 30 times for roughly twice
the criteria, and delivery falls. The mechanisms measured in section 4 (specification size, suite send-backs,
second passes that do not converge) all scale with criteria count, so they are where the medium cost comes from.

## 3. Where the time goes

### 3.1 By stage group (model-minutes, 15 runs)

| Stage group | Calls | Min | Share | Output | Reasoning share of output | Cached input |
|---|---|---|---|---|---|---|
| Acceptance suite authoring | 579 | 305 | 24.0% | 1.56M | 77% | 71% |
| Specification (architect) | 267 | 286 | 22.5% | 1.44M | 46% | 12% |
| Fixes | 290 | 208 | 16.4% | 1.00M | 77% | 66% |
| Planning (sprint plan 48, lead 83) | 137 | 131 | 10.3% | 0.62M | 63% | 48% |
| Sprint reviews (milestone 56, advice 32, security 19) | 129 | 109 | 8.6% | 0.49M | 83% | 39% |
| Build (drafting 39, builders 29) | 308 | 68 | 5.3% | 0.26M | 0% | 63% |
| Design review | 41 | 59 | 4.7% | 0.27M | 79% | 35% |
| Suite review and dispute | 150 | 47 | 3.7% | 0.13M | 9% | 70% |
| Specialist advice | 98 | 32 | 2.5% | 0.16M | 68% | 62% |
| Intake, tools, stack | 101 | 21 | 1.6% | 0.12M | 29% | 40% |
| Test round (model), escalation | 22 | 5 | 0.4% | | | |

Wall clock (the same 1,267 minutes, each second counted once): model calls 1,145 min (90.4%), harness commands
with no model call 91 min (7.2%), neither 31 min (2.4%). Calls overlap by only 3-34% inside a run, so a run is
close to serial.

### 3.2 What a second of model time is made of

A least-squares fit over the 2,122 calls (R² 0.75; two runs share the server, so it is an estimate): 11.2 s per
1,000 output tokens, 0.44 s per 1,000 uncached input tokens, 0.04 s per 1,000 cached.

| Part | Min | Share |
|---|---|---|
| Reasoning tokens | 643 | 51% |
| Visible output (documents, code, tool calls) | 401 | 32% |
| Prompt processing of uncached input | 225 | 18% |

189 calls (9% of calls) reasoned to their budget (30,000+ characters, the 8,000-token step budget or more) and
took 425 minutes, a third of all model time: 60 in suite authoring, 54 in the specification, 20 in sprint
reviews, 19 each in planning and fixes, 17 in design review. A model that fills whatever budget it is given makes
the budget the main cost setting. `REASONING_BUDGET` and `STEP_SIZED_REASONING_BUDGET` are on and unmeasured
(`docs/measuring.md` lines 109-110).

### 3.3 First pass against second pass

| First pass | Min | Second pass | Min |
|---|---|---|---|
| Intake, tools, stack | 21 | Specification revision after the review | 157 |
| Specialist advice | 32 | Design re-review | 12 |
| Specification first draft | 129 | Suite send-back rounds before the lock | 84 |
| Design review, first | 47 | Suite repairs after the build started (dispute, reopen) | 44 |
| Suite first writing (incl. 14 for later sprints) | 177 | Fixes | 208 |
| Suite review by the QA lead | 43 | Lead re-plans (after spent fixes or a milestone send-back) | 74 |
| Sprint plan | 48 | Repeat security, advice and milestone reviews | 34 |
| Lead's first plan (2 runs) | 9 | Build after a milestone send-back | 7 |
| Build | 60 | Dispute, escalation, review after escalation | 7 |
| Test round, first reviews | 76 | | |
| **Total** | **642 (51%)** | **Total** | **627 (49%)** |

### 3.4 Harness commands and idle

| Item | Count | Min |
|---|---|---|
| The product's own start run to its 20 s limit | 145 of 157 starts | 48 |
| Acceptance runs (CI gate 27, test round 14, release 8, milestone 5, others) | 392 | 61 |
| Release probes (510) and mutation probes (402) | | 28 |
| Installs | 89 | 4 |
| No call and no command | | 31 (2.4%) |

Review gates: 0 minutes (none switched on). Orphan gaps, pauses, resumes, rewinds: 0.

## 4. Where the second passes go, and what they returned

### 4.1 Specification: revision costs more than the draft and often does not converge

- A specification is **10,800 to 27,300 words (mean 18,400) for a brief of 212-397 words**, 50 to 100 times the
  brief, for products of 42 to 630 source lines. It is 19% of all input tokens and is what every later stage
  reads and every review finds contradictions in. `SPECIFICATION_SIZED_TO_THE_BRIEF` is built and off, unmeasured.
- First draft: 129 min. Revision after the one design review: **157 min in 14 of 15 runs** plus 12 of re-review.
  The first draft's parts are written with thinking off (0 reasoning); the revision's parts each reason to the cap
  (36 capped calls), which is why a revision costs more than the draft it revises.
- In 13 of 15 runs the gate itself recorded "N gating finding(s) not held: about the document, not the product".
  Only 4 runs held a finding as product-breaking. The 11 runs with nothing held still spent **105 minutes** on
  revision and re-review.
- In 8 runs the decision after the revision is "build from the latest specification... the workflow's checks
  still find M point(s) open". Findings before the revision against points open after it: 10→6, 8→5, 5→4, 4→3,
  5→3, and **4→9, 8→13, 3→9**. In three of eight the revision left more open than it was given.
- 12 specification calls ended at the 20,000-token reply limit (about 45 min); none was lost (salvaged).

### 4.2 Acceptance suite: three to five tests a criterion, rounds that end at the limit

- 382 locked tests for 221 criteria; csvsum-cli 27-32 tests for 6-9 criteria, textkit-lib 31-41 for 11. The
  acceptance code is 1.7 times the product code; with unit tests, tests are 3.5 times the product.
- First writing 177 min; send-back rounds 84; QA-lead reviews 43; repairs after the build 44.
- **8 of 15 suites were "locked after N round(s) with these still open"**: the rounds ran to their limit.
- **5 of 15 runs later found locked tests that "cannot pass for any product"** (dispute, then QA repair and a
  lock "on the harness's checks, without the QA lead's review"): both wordstats-cli runs, one csvsum-cli, one
  notes-api-js, one tasks-api. Two to five review rounds had not caught them; running the built product did, in
  minutes. One of the two runs in the pack delivered with cuts (wordstats-cli 18ec691d, AC-9 and AC-13) was cut by its own
  wrong locked test while the hidden suite passed 8/8.
- tasks-api 8af827d4 spent 68 minutes in suite authoring; one test (`test_ac17_ac20_start_sh...`) went through two
  repair cycles of four rounds each and was locked still open both times.

### 4.3 Fixes: 8% for the locked suite, 71% for unit tests and mutants

Locked criteria failing at the first CI gate after the build: 0 in 8 runs, 1 in 3 runs, 5, 6, 11 and 18 in the
other four (18 = the product did not start; fixed in under a minute).

| What the fix calls were shown | Calls | Min | Share | Ended as (minutes) |
|---|---|---|---|---|
| The product's own unit tests fail | 60 | 90 | 43% | fixed 64, left open 18, no outcome 8 |
| A mutant no unit test notices | 113 | 58 | 28% | fixed 22, left open 21, judged equivalent 15 |
| Edge probes of the contract | 28 | 21 | 10% | fixed 15, reverted 6 |
| Locked suite failing or product not starting | 41 | 17 | 8% | left open 16 (mostly wrong locked tests), fixed 1 |
| Cross-file, import, language-service, schema checks | 45 | 22 | 11% | unverified 17, left open 4 |

By outcome: fixed 102 min (49%), left open 59 (29%), unverified 17, closed as equivalent 15, reverted 6, none 8.
So about half of fix time ends with nothing measured as fixed. 14 of 81 fix visits wrote nothing (17%).
The unit-test path is the expensive one: a whole-file rewrite reasons to its cap, and "candidate fixes" sends
three candidates per file at once (notes-api-js 20f93f1c: 9 such calls, about 14 wall minutes, 40 minutes in that
stage). `CANDIDATE_FIXES_WHEN_STUCK`, `UNIT_TEST_FIX_BY_FAILURE` and `MUTATION_GUIDED_TESTS` are on and
unmeasured; `UNIT_TESTS_BESIDE_THE_SUITE` is built and off. The edge-probe fixes are the ones tied to the hidden
quality tests (99/99) and are cheap (21 min): keep them.

### 4.4 Planning and reviews

- **Sprint plan: 48 minutes to plan one sprint.** 13 of 15 plans are "1 sprint(s)" (fast delivery caps it at one
  up to 20 criteria); those 13 cost 34 minutes and 31 `SprintPlanOutput` answers were needed for 15 plans.
- Lead: 83 min, of which 74 are re-plans after spent fix attempts or a milestone send-back (one advice item "not
  built" after an *accepted* milestone cost notes-api-js 20f93f1c an 18-minute lead visit plus repeat reviews).
- Milestone review: 21 reviews, 17 accepted, 4 changes required (3 runs); every sprint ended "accept".
- Security review: 21 reviews, 19 min: 0 critical, 1 high, 2 medium, the rest low, info or "passed". The four CLI
  and library runs got a security review each and all passed or found info only.
- Advice: 32 min to consult, 32 min to review whether it was built (17 reviews, 5 "not built" items), plus the
  send-backs those items cause. At least 64 minutes direct, about 5% of the batch.

### 4.5 Prompt cache

| Reason | Calls | Uncached tokens | Prefill min (est.) | Avoidable? |
|---|---|---|---|---|
| stable (only the new messages) | 993 | 6.1M | 40 | no |
| first call of a stage | 359 | 7.3M | 51 | no |
| first of a conversation (one-shot calls, parts) | 264 | 4.8M | 30 | partly (shared prefix) |
| **evicted** (same prefix, nothing read) | 122 | 6.0M | 51 | yes |
| **opening changed** (request 144, specification 123, memory 15) | 282 | 5.4M | 35 | partly |
| **history rewritten** | 88 | 2.3M | 15 | yes |
| **tools changed** | 14 | 0.6M | 4 | yes |

- Evictions follow from `MODEL_SESSION_SCOPE=request` (`docs/STATE.md`, Models row): each request gets a fresh
  balancer session, so a conversation's next call can land on the other llama.cpp server. Largest: suite
  authoring 42 calls / 2.2M tokens, planning 12 / 0.7M, sprint reviews 16 / 1.1M. Worst run: tasks-api 8af827d4,
  22 evictions, 1.4M tokens.
- Opening changed is mostly parts written side by side (specification parts 74 calls, drafting 139 calls at 0-1%
  cached, rewrite candidates 30): each part's request differs before the shared text, so siblings share nothing.
- All four avoidable reasons together: 14.3M tokens, about 104 min (8% of wall) as a ceiling; realistically half.

### 4.6 Small things

- The own-start check: 145 starts ran to the 20 s limit, 48 min, 5.3 min per service run. Both fixes are built
  and off (`OWN_START_ENDS_WHEN_IT_LISTENS`, `OWN_START_REUSED_ON_UNCHANGED_CODE`).
- textkit-lib bd277390 (a library) ran `sh start.sh` 9 times to the limit (3 min); its sibling d7b97c1f used the
  import check and took 0 s. A library kind should have nothing to start.
- Mutation probes at release: about 17 min of commands across the batch. Fine.
- Reverts 6 (6 min), disputes 4 (3 min of judging; their cost is the 44 min of suite repair), escalations 9
  calls (2 min, all decided automatically).

## 5. Does the spend justify the product?

For small briefs, yes on outcome and no on price. Every run delivers a product that passes all hidden and quality
tests with honest notes, which is the hard part. But 85 minutes and 5.7M tokens for 100-600 lines of code is 13
seconds and 15,000 tokens a line; the product's code takes 5% of the run, and about half the run is passes whose
return this batch cannot show: revisions that leave more points open, review rounds that end at their limit and
miss the tests the product then disproves, fix time that ends "left open". The same structure on a medium brief
costs 8 to 30 times more and has not delivered. The spend is defensible only once each second pass has either a
measured return or a stop rule.

### The cheapest pipeline that should be equally good (to be proven by measurement)

1. Intake and stack as now (1.4 min).
2. A specification sized to the brief: contract, data model, file plan, decisions; target a third to a half of
   today's words. No separate advice calls for a brief under about 20 criteria; the architect covers the domains.
3. One design review; a revision only when a finding is held as product-breaking, written with the first draft's
   settings, limited to the sections named.
4. The suite written once, one or two tests a criterion; mechanical checks, then the build.
5. Build (4 min today).
6. **Run the suite on the built product before any QA-lead round**: a test that fails on a product goes to the
   dispute at once (it is what found all five wrong tests); the QA lead reads once, after that evidence.
7. Fix only what the locked suite, the start check and the edge probes show. Unit-test failures: one attempt
   chosen by the failure side, then quarantine with a note. Mutants: a fixed small budget per run.
8. One closing review (milestone and security in one call for a single-sprint product; no security review for a
   product that opens no port and reads no untrusted network input); no sprint-plan call for one sprint.

Estimated from the measured first-pass components plus the fixes that were tied to hidden-test value: about 50
minutes a run against 85 (40% less), before any reasoning-budget tuning. An estimate, not a result.

## 6. Proposals, ranked

Savings are per run on this batch's mix (85 min); "risk" is risk to hidden score, quality score or verdict truth.
Owner rule kept: every item is either deterministic, or behind a switch and kept only with measured no loss.

### Measure first, costs no model time

| # | Proposal | Evidence | Expected saving | Risk |
|---|---|---|---|---|
| M0 | **Replay the stage snapshots through the hidden scorer.** Each workspace keeps `refs/harness/stages/<ms>-<stage>` (checked on 82aa4dcd: one per stage, incl. the first `ci_gate`). Score hidden and quality tests at: first CI gate, after the fixes for the locked suite, after the unit-test and mutant fixes, after each milestone send-back, release. 15 runs, no model call. | 8 of 15 first builds already pass the locked suite; no data says what the later 420+ minutes added to the hidden score | Decides M3, M4, M6 and the lean pipeline with data instead of pairs of runs | none (read-only) |

### Build now (deterministic, or a bug)

| # | Proposal | Evidence | Expected saving | Risk |
|---|---|---|---|---|
| B1 | No sprint-plan model call when the cap allows one sprint: the harness writes the one-sprint plan (all criteria, all adopted advice) itself. | 13 of 15 plans are one sprint; 34 min, 2-3 calls each | 2.6 min/run (3%) | very low: the plan's content is forced by the cap; keep the call for 2+ sprints |
| B2 | A library or CLI kind never runs `start.sh` as its own-start check, whatever file exists. | bd277390: 9 starts to the 20 s limit; sibling 0 s | 3 min on such runs | none |
| B3 | Report, in `loop.sh effects` and the ledger, minutes by first pass / second pass and by fix kind and outcome (the tables in 3.3 and 4.3), and reasoning minutes by stage. | none of these is in the ledger today; they are the first-order costs | none itself; makes every item below measurable per run | none |
| B4 | A milestone that was accepted is not reopened for one "not built" advice item on a single-sprint fast run: record it as an open gap in the release notes (the rule already used when no revision is left). | 20f93f1c: 18 min lead + repeat reviews after an accepted milestone; 616d4d3b two extra rounds | about 2 min/run mean, 15-20 on the runs hit | low: advice items are not criteria; the gap stays visible. Behind a switch if the owner wants the send-back kept |

### Measure first (built or small to build; keep only with no measured loss)

| # | Proposal | Evidence | Expected saving | Risk |
|---|---|---|---|---|
| M1 | Turn on `OWN_START_ENDS_WHEN_IT_LISTENS` and `OWN_START_REUSED_ON_UNCHANGED_CODE` for the next pair per service family. | 145 starts, 48 min, already built | 5 min per service run (5-7%) | low: a product that fails more than 20 s after listening would be missed |
| M2 | `MODEL_SESSION_SCOPE=conversation` for agent conversations, `request` kept for one-shot fan-outs (the code already distinguishes them, LF.1576). | 122 evictions, 6.0M tokens, about 51 min | 2-3 min/run (3%) | none to quality; throughput could fall if one server idles: watch model-busy share |
| M3 | Fast delivery: no specification revision when the design gate holds no finding as product-breaking; findings go to the builders as known risks (as they already do after the unreviewed revision). | 105 min in 11 runs; open points rose after revision in 3 of 8 | 7 min/run (8%) | medium: a revision may remove a contradiction a builder would follow. M0 cannot answer this; 2 on / 2 off on csvsum-cli, tasks-api, notes-api |
| M4 | Unit-test and mutant fixing held to a budget: one fix attempt per failing unit-test cause, then quarantine with a release note; mutants capped per run (for example 2 fixes, no candidates). Edge-probe and locked-suite fixes unchanged. | 148 of 208 fix-minutes; 39 of them ended left open, 15 judged equivalent | 4-6 min/run (5-7%) | medium for handoff quality (unit tests are delivered), none for hidden tests if M0 shows no hidden change after those fixes |
| M5 | Reasoning budgets by stage, measured: revision parts and rewrite candidates at the first draft's setting (thinking off or 2,000 tokens); suite-author steps 8,000 → 4,000; milestone and advice reviews 12,500 → 4,000. One stage group per pair. | 189 capped calls = 425 min; draft parts with thinking off produce the specification that 8 of 15 first builds pass on | 10-15 min/run (12-18%) if half of the capped reasoning goes | medium to high per stage: this is where quality could move; one group at a time, hidden + quality + mutation + false-acceptance held |
| M6 | Suite review after evidence: run the suite on the first build before the QA-lead rounds; send-backs before the build only for mechanical "cannot pass" checks; at most one QA-lead round. | 8 of 15 suites locked at the round limit with points open; 5 of 15 had wrong tests found only by the built product; 84 + 43 min | 5-7 min/run (6-8%) | medium: a weak test is no longer strengthened before the build; mutation score and false acceptances are the guard |
| M7 | Measure the three built size switches as one "sized to the brief" arm: `SPECIFICATION_SIZED_TO_THE_BRIEF`, `FEWER_OVERLAPPING_CRITERIA`, `ADVICE_SIZED_TO_THE_BRIEF` (then `UNIT_TESTS_BESIDE_THE_SUITE`). | specification 18,400 words for a 250-word brief; 382 tests for 221 criteria; advice 64+ min | 8-12 min/run directly, more downstream (19% of all input is the specification) | medium: fewer words may drop a rule; the hidden and quality suites are the guard. Highest value for medium briefs |
| M8 | Parts written side by side share their prefix: put the text common to all parts (facts, specification) first and the part's own request last, one session per stage for the first part, then fan out. | opening changed: 5.4M tokens; drafting 139 calls at 0-1% cached | 1-2 min/run | none to quality |
| M9 | One closing review call for a single-sprint product (milestone + security), and no security review for a product with no port and no untrusted input. | 21 security reviews: 1 high, 2 medium, rest low/info/passed; 19 min + 32 advice review | 2-3 min/run | low to medium: the one high finding (bookmarks) must still be found; keep security for services |

### Drop (not worth building now)

| # | Item | Why |
|---|---|---|
| D1 | PX.4 append-only history, PX.7 slot affinity by `id_slot`, PX.8 snapshot side-car, slot save/restore | History rewritten is 2.3M tokens (15 min in 15 runs); evictions are answered by M2's one setting. The whole cache ceiling is 8% and the realistic gain 3-4%; reasoning and second passes are 5 to 10 times larger |
| D2 | More work on repeated reads, identical calls, invalid tool calls, lost replies | All low on this batch (6% redundant reads mean, identical calls at most 5%, 0 lost replies, 0 invalid calls) |
| D3 | Tool-schema trimming for cost | Tool schemas are 7.5% of input and cached; `LEAN_TOOL_LISTS` already fired in every run |
| D4 | Parallel mode as an efficiency lever for small briefs | Overlap inside a run is 3-34%; two runs already fill the four slots, so more fan-out moves time between runs, it does not save it |
| D5 | Shortening idle or gate waits | 2.4% idle, 0 gate minutes |

### Order

M0 and B3 first (no model time, and they turn the rest from estimates into measurements); B1, B2, B4 in the next
bundle; then M1 + M2 together (no quality path), then M3, M6, M4 one at a time on the families where each is
largest (csvsum-cli and tasks-api for M3 and M6, the two notes-api-js runs for M4), then M5 one stage group at a
time, then M7 as the first medium-brief arm. If every measured item held, the estimate is 45-55 minutes a run
against 85 with the same hidden and quality scores; the items do not add up linearly (M3, M5 and M7 overlap).

## 7. Limits of this analysis

- 15 runs, one or two per family, all passing: there is no variation in hidden score to correlate cost against.
- The pack's ledger has 15 rows; the sixteenth counted run (bookmarks-py 2) was scored after it was cut.
- Seconds per call are the harness's own "model call" steps matched to replies by stage; with side-by-side calls
  a few are matched to a sibling, which does not change the stage totals. The split into reasoning, visible
  output and prefill is a fit (R² 0.75) under shared load, good to a few points.
- Reasoning share is by characters (the transcript's `reasoning_chars`); the ledger's own estimate agrees
  (45-67% per run).
- "First pass / second pass" is read from stage order; about 20 minutes could be argued either way.
- Source-line counts are rough (non-blank lines by extension; the bookmarks run includes pack files).
- Work files, if the main session wants to rerun or extend: `/tmp/claude-1000/s/287417583506/scratchpad/waste-work/`
  (`an.py` builds the per-call table, `a2.py`-`a8.py` the tables above).
