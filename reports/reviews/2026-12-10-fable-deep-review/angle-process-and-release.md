# Fable deep review 2026-12-10: process, architecture and release readiness

Reviewer: Fable 5.2, read-only. Evidence: the 15 scored runs on 15fb1e8 in the pack (ledger, `bench.json`, `DELIVERY-NOTES.json`, product workspaces), `data/kpi/ledger.csv` (755 rows), `docs/PRODUCT.md`, `docs/STATE.md`, `docs/improvement-plan.md`, `docs/measuring.md`, `docs/archive/plans/fix-log.md`, `reports/`. Nothing was run, changed or deployed.

Not established here: per-stage minutes (I used `acceptance-history.jsonl` timestamps as a proxy), whether the firing signals are complete (several are known to be missing), anything about the two live runs, and the UI or install path as a user meets them.

## Summary

1. On small briefs the product side is solid: 15 of 15 runs pass every hidden and quality test. The count measures that and little else.
2. The harness's own judging layer is now the main source of bad outcomes. In the last 70 scored runs, 22 were marked not deliverable with every hidden test passing, against 2 real hidden losses.
3. One of the 16 "clean" runs shipped a visibly wrong product: a text library with a stray "Tasks API" web server, a `start.sh` that launches it and a README telling the user to start it. Hidden tests, the verdict and the per-run review all missed it.
4. The specification is 45 to 90 times the size of the brief. Its review ends unresolved in 9 of 15 runs, and the "contradictions" it ships to the user are mostly not contradictions.
5. Two release mechanisms recur as noise in every run: interface-contract lines nothing can check (15 of 15 runs) and start-script criteria no locked test can prove (the cause of most cuts).
6. The 24-run count is a weak release criterion: tuned families, restarted after each fix bundle, no page-only or Node full-stack family, one prose brief, nothing on medium briefs or UI quality.
7. Complexity is past what the measurement plan can ever pay down: 138 switches on in every run, 106 of 127 registered switches without a verdict, 99 with no firing record in these 15 runs.
8. For 12-15, the biggest risks are a first user's brief that does not look like a benchmark, a medium brief being accepted, and a wrong or noisy verdict the user cannot check.

## Findings, ranked

### 1. The verdict layer fails more often than the product

- Last 70 scored runs in `data/kpi/ledger.csv`: delivered and full hidden 40; **not deliverable and full hidden 22**; cuts and full hidden 5; real hidden loss 2.
- On 9711c68, 3 of 9 runs were false alarms (`reports/product-reviews/2026-12-10-rc-rc9-*-false-alarm*.md`). Each came from a release check judging by something nobody vouches for: a README start line read from the wrong folder (LF.2146, then again in another form, LF.2149) and a "binary" fixture the builder wrote as text (LF.2148).
- On 15fb1e8 there are 0 false alarms in 16, but the fixes are point patches of single forms. The fix log has 53 rows repairing a false alarm or false finding of the harness's own checks, and 39 rows on the README and stranger replay alone.
- A real user has no hidden tests. A false "not deliverable" looks exactly like a true one.

**Change (build-now):** a release-time check may block only on evidence the harness authored and reproduced: locked suite red, product does not start from the delivered copy, a secret in the code. Every other release probe or replay finding becomes a delivery note unless a second, independent execution confirms it. Record the false-alarm rate per check in `loop.sh effects` from benchmark runs, and retire a check whose blocks are wrong more often than right.

### 2. A counted "clean" run delivered the wrong shape of product

- run-bd277390 (textkit-lib 2, verdict `delivered`, hidden 8/8, counted): the workspace holds `tasks_api/main.py` (an `http.server` "Tasks API"), an empty `text_toolkit_library/__init__.py`, `requirements.txt` naming bcrypt, and `start.sh` ending `exec .venv/bin/python -m tasks_api.main`.
- Its README says "Then start it; it stays running until you stop it" and lists `DATA_DIR` in a configuration table for a pure library.
- Cause: `.harness/stack-pack.json` says pack `proven-setup` (the custom-stack path); the other textkit run (run-d7b97c1f) used `python-library` and is clean (48 lines of code). The setup stage wrote a service scaffold; the files are harness-owned, so no later stage could remove them.
- Every stage saw it and stepped round it. `docs/sprint_plan.md` and `docs/milestone_review.md` call them "leftovers from a different product ... not touched". The delivery notes even warn "the product serves through a development server".
- The scorer's handoff score was 0.875 (`readme_says_how_to_start: false`). The run review (481 characters) reports only scores.

**Changes (build-now):**
- Stack selection takes the supported pack whenever one matches the brief's language and product kind; the custom path only when none does. Same brief, same pack.
- At release, a file that no product file, test or manifest names, and a `start.sh` in a product whose kind has nothing to start, is removed (or blocks). Harness ownership must not make a file undeletable by the harness itself.
- The count's definition of clean adds handoff 1.0 and "no file outside the specification's file plan and the pack's own list".

### 3. The specification loop is heavy, inconclusive and noisy

- Size: briefs are 212 to 397 words. `docs/technical_specification.md` is 10,840 to 27,307 words; all run documents together 23,000 to 53,000 words. The product is 48 to 777 lines of code.
- Outcome: 9 of 15 runs leave the design review with "build from the latest specification, recording the open points as known risks" (`.harness/decisions.json`). All 15 pass every hidden test, so the open findings did not predict anything.
- Noise: 49 delivery notes in 8 runs say "the specification says opposite things on X". Samples from run-18ec691d: on "configuration files" both sections say there are none; on "Counter" both say `most_common` is not used for ordering; on "trailing newline" one sentence is about counting lines and the other about printing JSON. tasks-api 1 alone carries 12.
- Cost: the time before the first suite measurement is 518 of 1,267 minutes (41%) across the 15 runs.
- The one specification fault that cost hidden tests recently (wordstats on 9711c68, LF.2147) was the specification departing from the brief, which a check for contradictions inside the specification cannot see.

**Changes:**
- **build-now:** contradiction findings do not go into `DELIVERY-NOTES.json` unless they concern a criterion's observable behaviour; the rest stay in `docs/decision_log.md`.
- **build-now (no model):** replay the 49 shipped contradiction findings and label each real or not; hold the check to statements that give different values for the same named route, status, field or quantity. Keep it only if precision on that set is above about 80%.
- **measure-first, first in the queue:** `SPECIFICATION_SIZED_TO_THE_BRIEF` (LF.2122, built, off). Two on and two off on textkit-lib, csvsum-cli and tasks-api. It attacks size, review rounds and contradiction count at once.
- **measure-first:** spend the saved review effort on a brief-against-specification check (each brief sentence has a specification line that says the same thing), since that is where losses came from.

### 4. Criteria no locked test can prove produce most of the cuts

- tasks-api 1 (run-8af827d4): AC-17 and AC-20 rest on one locked test of `start.sh` that "cannot pass whatever is built" (a health wait in the test's own code).
- bookmarks-py 2 (run-ca0074a0, review file): AC-14, the start-script line, shipped deferred "because no test may read or run `start.sh`".
- wordstats-cli 2 (run-18ec691d): AC-9 and AC-13 share one locked test that cannot pass; the dispute ruled only after the room for repair was spent.
- Source: every benchmark brief has an Interface line "The project directory has a `start.sh` that starts the service on 127.0.0.1 at the port in `PORT` ..." and the criteria reader turns Interface lines into criteria. The harness already proves this itself: the acceptance fixture starts the product through `start.sh`, and the own-start and stranger checks run it.
- tasks-api 1 also ships 8 notes "AC-n ships deferred ... sprint-2 criteria whose tests are written when those sprints start". The run had two sprints and ended with 34 locked tests green, so this reason looks stale (not verified in code).

**Changes (build-now):**
- At intake, mark criteria about starting, port, data directory and surviving a restart as harness-proven. The harness's own start and restart checks prove them; no model writes a test for them; they never count as a cut.
- A deferral reason is re-evaluated at release against the final lock; one whose reason no longer holds is dropped.
- **measure-first:** `CONTESTED_TESTS_CONFIRMED` (already queued), judged on criteria shipped unproven.

### 5. Interface-contract lines nothing can check, in every run

- 15 of 15 runs carry "N line(s) of the interface contract were not checked at release" (20 notes).
- CLI and library runs: 0 lines checked in all 6 (`contract-probe.json`: `considered` 16 to 24, `skipped` all). Reason given: the command names a file "only the locked tests make".
- Services: 1 to 12 of 13 to 34 lines skipped: "a route with a parameter in it", "the probe sends a bare request".
- A bug: in run-f43ad96b 16 lines were skipped with "'`python' is not permitted for role 'testing_specialist'": the command's opening backtick was taken as part of the program name.
- The design review raises unparseable lines as [major] ("follow none of its forms, so nothing can check them") in three runs, and the run goes on with them unchanged.

**Changes:**
- **build-now:** strip code quoting before the allow-list check (test from the captured line).
- **build-now:** the contract is rendered by the harness from structured fields (method, route, condition, status; or command, arguments, exit), never accepted as free text. A line that cannot be rendered is refused when the specification is written, not reported at release.
- **build-now:** one summary line in the delivery notes, and only for lines that also have no locked test.
- **drop:** the release contract probe for CLI and library products, unless it runs inside the locked suite's own fixtures. Today it checks nothing there and only produces a note.

### 6. Delivery notes read like a defect list for a working product

- 5 to 34 notes per run (median 12) on products that pass everything.
- run-82aa4dcd ships four notes under "The suite was locked with this still open" that are praise: "This is thorough and appropriate", "This is a strong test", "This is well-designed". The review-finding reader takes every paragraph as a finding.
- run-bd277390's notes cite `tasks_api/main.py` in a text library (finding 2) without saying it should not be there.

**Change (build-now):** three sections only: criteria shipped unproven; open risks (a gating finding, an unheld behaviour); assumptions made at intake. A review remark with no requested change is not a finding (parser test from the captured run-82aa4dcd review). Everything else stays in `docs/`.

### 7. A gating finding open at release, and a unit gate that passes on zero tests

- run-ec357203 (bookmarks-py 1, `delivered`): the milestone review's [major] finding is that the page's Vitest tests never run. The harness-owned `vite.config.ts` collects `tests/client/**`, the tests are at `tests/test_page.test.js`, and `npm test` runs with `--passWithNoTests`. "npm test -> OK" proves nothing for the page.
- `GATING_FINDING_HOLDS_RELEASE` fired once and the release went on.

**Change (build-now, pack and gate):** the unit runner fails when test files exist that it did not collect; the pack states the collected path to the builder in its contract. Run `verify_packs` on the changed pack.

### 8. The 24-run count is a weak release criterion

- **Power.** 24 of 24 gives a 95% lower bound of 88% on the clean rate; 3 of 3 for one family gives 37%.
- **Restarts.** The count was restarted after 9711c68 produced 5 clean of 9. Counting only from the last fix bundle makes the final number optimistic.
- **Tuned set.** The ledger has 755 rows and the fix log about 2,150 fixes on these families. Fix rows cite hidden-test losses directly (LF.1273, LF.2147), so the hidden tests are a development set.
- **Coverage.** The 8 families are 6 Python services, commands and a library, 1 Node service and 1 Python full-stack. The supported matrix (`docs/PRODUCT.md` 1.4) also promises `browser-javascript`, `browser-react`, `fullstack-node` and `node-hono-native-api`: none is in the count.
- **Prose briefs.** Only csvsum-cli has no Interface section. The other held-out customer briefs are outside the count: expenses-api (hidden 1.0 in all 6, but not deliverable in 2 of 6, the latest on 967cdd0) and fullstack-reading-list (hidden 0.6, 0.4, 1.0, 1.0; one `delivered` at 0.4, one not deliverable at 1.0).
- **Definition.** `delivered_with_cuts` counts as clean (3 of 16, a fourth in bookmarks-py 2), and finding 2 shows a clean run need not be a right product.
- **Variance the count cannot see.** The same brief gives 11 or 21 criteria (tasks-api), 34 or 16 locked tests, 174 or 101 minutes; wordstats 22 or 11 tests; textkit a different pack.
- **Suite strength.** Mutation score of the locked suite: median 0.667, range 0.417 to 1.0. Hidden tests pass because the model builds a small brief correctly, not because the locked suite forces it. That protection thins as briefs grow.
- **Not measured at all:** medium briefs, UI quality (the `screenshot_rubric` column is empty in all 15 rows, the page run included; `PAGE_PROBE` fired in 2 of 91 runs), change requests on an existing product (tasks-api-change: 2 runs, mean 0.5), a brief written by someone else, another model.

**Changes (build-now, no harness change):**
- Finish the count, and state it as what it is: at least 88% clean on tuned small briefs.
- Before 12-14, run a held-out batch on the same frozen version: expenses-api x2, fullstack-reading-list x2, web-todo x1, notes-api-hono x1, and two briefs written fresh for this batch in prose with no Interface section (one command, one service). About 12 hours on two slots. Make this the go/no-go: at least 7 of 8 with an honest verdict and no hidden loss.
- Report cuts separately from clean, and add the finding-2 conditions to "clean".

### 9. Complexity has outrun the ability to measure it

- Size: 629 source files, 244,630 lines; `graph/workflow.py` alone 11,370 lines; 2,035 test files, 232,412 lines. 796 fix rows since 11-20 (LF.1160 to LF.2149); 423 commits since 12-01.
- Switches: 138 are on in every one of the 15 runs. `docs/measuring.md` lists 127; 106 have no verdict; 116 have two or fewer off runs; 54 have no run counted in either arm.
- Firing: 99 of the 138 left no firing record in these 15 runs. Some of that is missing signals (`CONCURRENT_WRITE_PROBE` probed in 9 runs but shows as not fired), which is itself the problem: "never acted" and "acted" cannot be told apart.
- The measurement plan asks 2 on and 2 off per family per switch. For 106 switches that is several hundred runs; at about 85 minutes each on two slots it will not happen.
- Fix-on-fix: 138 of 796 rows cite an earlier fix. By subsystem: README and stranger replay 39 rows, dispute and reclassification 35, contract probe 32, contradiction check 22. All four are past the owner's "step back after three point fixes" rule.
- The register has faults of its own: the four `PREMIUM_*` bundles show 0 runs on; `PRODUCT_PREVIEW` (default off) shows 53 runs on; `docs/improvement-plan.md` says 58 switches and 412 runs, `docs/measuring.md` 505, the ledger 755.

**Candidates to drop (each fails its own keep rule or cannot act):**

| Switch or mechanism | Evidence | Tag |
|---|---|---|
| `WEB_TOOLS_OFFERED` | 0 model calls in about 3,500 offers (plan section 6); the schemas cost tokens in every request | drop (keep the harness-run lookups) |
| `REVIEWS_WITHOUT_REASONING` | register: hidden 0.89 on / 0.98 off, minutes 98 / 88; on in all 15 runs. Arms are across commits, so confirm with one same-version pair first | measure-first, then drop |
| `SUMMARISE_LATER_WITH_HEADROOM`, `QA_PROMPT_TRIMMED` | 0.74 on / 0.97 off; "no saving, drop the QA trim" already written in the plan | drop the code |
| `SPRINT_TIME_BUDGET`, `NEAR_GREEN_REPAIR_TO_ROUND` | fired 0 of 112 runs | drop |
| `LEAN_PROMPTS_FOR_STRONG_MODELS` | cannot act on a local model; no hosted arm planned before launch | park out of the on-set |
| Release contract probe on commands and libraries | checks 0 lines in 6 of 6 runs | drop (finding 5) |
| Contradiction notes in delivery notes | finding 3 | drop from the notes |

**Process changes:**
- **build-now:** every switch is declared with a firing signal and an expiry (a number of runs). At expiry with no verdict it is removed with its tests, not parked.
- **measure-first (after launch):** one group arm instead of 106 single arms: all doubtful switches off against today's on-set, on the 8 families (16 runs). Then bisect only if a score or time moves.
- **build-now:** a design review of each of the four fix-on-fix subsystems before any further point fix in it.

### 10. Where the time goes on a small brief

- Proxy from `acceptance-history.jsonl`: 41% of wall time passes before the first suite measurement (intake, specification, its reviews, scaffold, suite writing and lock). About 32% (410 of 1,267 minutes) passes after the first all-green measurement (probes, mutation work, reviews, release). Building and fixing to green is roughly a quarter. For sprinted runs "first green" can be a first-sprint suite, so the last figure is approximate.
- Reasoning is 62% of output tokens (median); input is 1.8 to 11.4 million tokens a run.

**Change (measure-first):** after the count, the two cheapest time levers are the specification size (finding 3) and what runs after green. Get per-stage minutes into the ledger first (build-now, tooling only) so this is measured, not inferred.

### 11. What does not scale to medium and large briefs

- Specification growth: at 45 to 90 times the brief, a medium brief's specification exceeds what a stage can hold. The failed medium run's specification file ended as 349 words with 19 empty headings (`reports/reviews/2026-12-09-fable-medium-run-review.md`).
- The contradiction check compares sections pairwise; its noise grows faster than the specification.
- One locked suite on one server and one store: the medium run's suite locked a sign-in limit that its own 72 other tests broke.
- The fix loop: 44 fix stages, 2 fixed, 42 defects raised, 1 closed. On small briefs it works because 1 to 5 defects are raised per run.
- Deferral: sprints were accepted with sign-up itself deferred. On small briefs the same mechanism produces finding 4's false cuts.
- People: 47% of the medium run's 39.5 hours was waiting at gates.
- The answers (LF.2109 to LF.2127) are built and unmeasured. The docs disagree on one: the plan says the chained-part start is built (LF.2127), `docs/measuring.md` says "LF.2119 start of the next part is not wired".
- `FIT_CHECK_BLOCKS` is off, so a medium brief is warned about and then run.

**Changes:**
- **build-now for launch:** `FIT_CHECK_BLOCKS` on (or an explicit typed confirmation) for briefs outside the measured envelope. The review's own estimate for a full medium delivery is about 1 in 7.
- **measure-first after launch, in this order:** the no-model medium copy (done: 36 to 54-60 of 73); a hand-cut two-part medium brief; then `MEDIUM_BRIEF_AS_CHAINED_PARTS`. No medium claim to users until two full deliveries.

### 12. The documents that steer the loop are out of date

- `docs/STATE.md` is the mandatory first read. Its "Live now" table says model `qwen3.6-35b-a3b` (runs use `qwen4-35b-a3b`, owner decision and every `bench.json`), harness 967cdd0 deployed 12-05 (15fb1e8 is live), phase `rc-rc9`. "The last three runs" are from 11-23 to 11-25, and "Next actions" are 11-25 items. Only the generated header and the Suites row are current.
- The owner decision that the new model "gets its diagnosis before it is trusted for tuning" has no record of being done (STATE still says "not yet measured by the new diagnosis"). Unverified.
- The 16 rc10 run reviews are 365 to 1,272 characters and restate scores. `end-of-run-product-review` asks for more, and finding 2 shows what the short form misses.
- The freeze of 12-10 02:40 JST was broken at 08:50. That was the right call on the evidence, but 48 fixes (LF.2102 to LF.2149) went live in one bundle five days before launch, with 2 to 3 runs per family behind them.

**Changes (build-now):** `loop.sh state` writes the whole "Live now" table from the deployment and the ledger; the stale sections are deleted. Each run review gets a generated block: files shipped against the specification's file plan, pack, counts of notes by kind, cuts with their reason.

## Ranked improvement plan

### Build now (before 12-15 unless marked; none changes what a builder does)

| # | Change | Finding | Size | Note |
|---|---|---|---|---|
| 1 | Held-out batch of 8 runs as the go/no-go; redefine "clean" | 8, 2 | no code | start as slots free up; the two fresh briefs take an hour to write |
| 2 | `FIT_CHECK_BLOCKS` on, or a typed confirmation, for briefs outside the envelope | 11 | S | a setting plus copy |
| 3 | Same brief, same pack; stray scaffold files removed at release | 2 | S-M | outcome-changing: allowed into the frozen version as a verdict-class bug, or held and stated as a known gap |
| 4 | Delivery notes in three sections; praise is not a finding; contradictions out of the notes | 6, 3 | S | wording and a parser test; does not touch the build |
| 5 | Harness-proven criteria (start, port, data directory, restart); stale deferral reasons dropped | 4 | M | after launch if the freeze holds |
| 6 | Contract lines rendered from structured fields; backtick bug; one summary note | 5 | M | the backtick bug alone is S |
| 7 | Release checks block only on harness-authored, reproduced evidence | 1 | M | after launch; design review of the release gate first |
| 8 | Unit gate fails on uncollected test files; full-stack pack path | 7 | S | `verify_packs` after |
| 9 | `loop.sh state` writes the whole live table; generated block in run reviews; per-stage minutes in the ledger | 12, 10 | S | tooling |
| 10 | Switch expiry and mandatory firing signal | 9 | S | tooling and a rule |

### Measure first (after the count, same frozen version, in this order)

1. `SPECIFICATION_SIZED_TO_THE_BRIEF`: 2 on, 2 off on textkit-lib, csvsum-cli, tasks-api.
2. Contradiction check precision on the 49 shipped findings (no model); then narrowed or removed.
3. `CONTESTED_TESTS_CONFIRMED` on tasks-api and wordstats-cli: criteria shipped unproven.
4. `REVIEWS_WITHOUT_REASONING` off, one same-version pair on two families.
5. One group arm: all doubtful switches off against the on-set, 16 runs.
6. `FEWER_OVERLAPPING_CRITERIA`: variance in criteria and locked-test counts for one brief.
7. Medium: hand-cut two-part brief, then `MEDIUM_BRIEF_AS_CHAINED_PARTS`.

### Drop

- `WEB_TOOLS_OFFERED` to the model; `SPRINT_TIME_BUDGET`; `NEAR_GREEN_REPAIR_TO_ROUND`; `SUMMARISE_LATER_WITH_HEADROOM`; `QA_PROMPT_TRIMMED` (code and tests, not only the default).
- The release contract probe for commands and libraries.
- Per-switch 2+2 arms as the standing method, in favour of group arms and expiry.
- The single-family 3 of 3 as evidence of anything; report the pooled rate with its bound.
- New point fixes in the contradiction check, the stranger replay, the dispute path and the contract probe until each has had its design review.

## Launch-risk list for first users on 12-15

| # | Risk | Evidence | Likelihood | What to do before 12-15 |
|---|---|---|---|---|
| 1 | A user's brief is prose, has no Interface section, or is simply different from the benchmarks | expenses-api not deliverable in 2 of 6 at full hidden; reading-list 2 hidden losses in 4 with one false acceptance; the 11-16 launch review found 1 of 19 non-benchmark runs completed | high | the held-out batch (plan item 1); a brief template with an Interface section in onboarding |
| 2 | A medium brief is submitted and runs for a day to a partial result | about 1 in 7 full delivery; 39.5 hours; `FIT_CHECK_BLOCKS` off | high if not blocked | plan item 2 |
| 3 | A working product is marked not deliverable | 22 of the last 70 scored runs; 0 of 16 on 15fb1e8 | medium | tell beta users how to read a verdict; operator checks each not-deliverable run in the first week |
| 4 | A wrong-shaped product is marked delivered | run-bd277390 | medium (1 of 16) | plan item 3, or an operator look at the file list of each delivered run |
| 5 | The delivery notes make a good product look broken | 5 to 34 notes a run; false contradictions; praise filed as open problems | certain | plan item 4 |
| 6 | A page product looks poor or its page tests never ran | no UI measure in the count; one page family; Vitest collects nothing | medium | say "services, commands and libraries first; pages experimental" in the beta scope, or run web-todo and reading-list in the held-out batch and decide |
| 7 | Queueing: 37 to 174 minutes a small run, two at once on one GPU | ledger | certain with 5 to 10 users | state the wait; show queue position; cap runs per user |
| 8 | The 12-10 bundle of 48 fixes has a regression not yet seen | 2 to 3 runs per family since | low to medium | no further deploy before launch except a verdict-class bug; held builds wait |
| 9 | Operator login is in tracked `docs/HANDOVER.md`; sandbox has no network egress filter in `in-container` mode | plan section 4 (owner action open); PRODUCT section 17 | owner action | rotate and move the login before the first invite; invited users only, as planned |
| 10 | Install and first run never tried by an outsider | launch readiness review, criterion 8 | medium | one dry run by someone who has not seen the repo |
| 11 | Model state: STATE names the wrong model; the qwen4 diagnosis is not recorded as done | finding 12 | low impact, cheap | confirm the stored diagnosis is for the served model |
| 12 | Host faults during unattended runs (disk, memory, Docker) | prior incidents in the handover notes | low to medium | check free disk and memory in `loop.sh ready`; nightly backup check already exists |

**My recommendation on the date:** 12-15 is defensible for a beta limited to small Python and JavaScript services, commands and libraries, provided the held-out batch passes 7 of 8 and items 2 and 4 are in. If the held-out batch comes in under that, the count of 24 should not overrule it.
