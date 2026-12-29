# Fable review of the frozen week: the medium brief (capability lane)

2026-12-30. One angle of the deep review the owner asked for on 12-29 22:45 JST. Read-only: nothing was started,
stopped, scored or changed. All times are JST. Model: `Qwen4 35B A3B GSQ-RCO` on `:2001`, frontier off.

## 1. The answer in short

1. **One medium run was delivered whole, not none.** `run-927bfecd` (medium-1, 12-25 09:02-16:12) completed with
   32 of 32 criteria, a locked suite of 75 passed and 0 failed, 17/17 hidden, 6/6 quality, handoff 1.0, in 430
   minutes. Its verdict is `delivered_with_cuts` (26 notes, none blocking). The 12-29 review's line "none has been
   accepted whole" is wrong for medium-1. For medium-2 it is right: 0 of 7.
2. **17 runs, 128 active hours, 1 delivery.** Eleven more runs left a product that passes every hidden test or all
   but one or two (9 with full marks, 2 short by one or two), and were failed or called not deliverable.
3. **What ended the 17 runs** (each run counted once, by what ended it):

   | What ended it | Runs | Hidden score of what was left |
   |---|---|---|
   | The foundation rule stopped sprint 1 | 6 | 5/20, 17/17, 1/20, 10/20, 19/20, 12/20 |
   | The whole-run budget | 4 | 17/17 four times |
   | The worker was killed for memory | 3 | 0/17, 15/17, 20/20 |
   | "More than half the criteria would be deferred" | 1 | 20/20 |
   | The cap of three escalations a run | 1 | 17/17 |
   | Completed | 2 | 17/17 delivered with cuts; 20/20 not deliverable |

4. **Too strict, or real gaps? Both, about half and half, and the harness cannot tell them apart.** In the four best
   runs that reached the end of sprint 2, 20 locked tests were failing at the stop. 10 are faults of the suite
   itself that the failure text proves, 3 probably ask more than the brief, and 7 are page behaviour that may be
   really broken (section 4). The hidden sets cannot settle those 7: each has exactly one page test, and it only asks that `GET /` answers HTML
   (`benchmarks/medium-1/hidden/test_task_dashboard.py:224`; `benchmarks/medium-2/NOTES.md`, "the one UI test asks
   only that `GET /` answers an HTML page"). Both briefs ask for a page where a person signs in and does the work.
5. **The stop rules were measured on small briefs and misfire on a two-sprint brief.** Five rules each ended a run
   whose product was working: the foundation rule's route-ownership test (it overrode the harness's own passing
   smoke), the half rule (it counts a criterion as lost when any test carrying its tag fails), the cap of three
   escalations (run-wide, and every sprint of every medium run ended by escalation), the release sending a run back
   for its own unit tests, and the budget, which then hands over sprint 1's commit instead of the best attempt.
6. **The hidden score of a failed run is not the score of what the user would download.** The scorer reads the
   workspace as it was left. The partial delivery is the commit of the last accepted sprint. In four runs I checked,
   the workspace is 4,781 to 7,385 inserted lines ahead of that commit (section 5). "17/17 on a failed run" describes
   work the harness then withheld.

## 2. Every capability-lane run of the week

Source: the `runs` table (17 rows named `CAP ...` created at or after 12-23 08:55 JST), `data/bench/<run>.json`,
`data/bench/mutation/<run>.json`, `data/kpi/<run>.json`, each workspace's `.harness/` records, and each transcript's
decision records. Mutation is the locked suite alone, then with the unit tests. "Locked" is the last suite result.
"Active" is the KPI's active minutes.

One correction to the shared brief: the lane did not run on `cba9b18e` from 12-23. `docs/STATE.md` line 70 and the
bench records give 57de4b64, 1c95d483, b8430861, c25e5891 until 12-25 09:01, then `cba9b18e`, then `30c00827` for the
last run. Runs 1-7 below are on the earlier versions; run 1 and run 3 are marked `mixed_versions`.

### medium-1 (team task dashboard, 32 criteria, 17 hidden, 6 quality)

| # | Run, start | Hidden | Quality | Mutation | Handoff | Locked | Active | How it ended |
|---|---|---|---|---|---|---|---|---|
| 1 | b607332b, 12-23 11:39 ("chained-on") | 17/17 | 6/6 | 0.25 (0.583) | 0.75 | 21/21 | 482 | Budget, 481 of 480. Sprint 1 accepted after one foundation re-plan; sprint 2 never started. 16 of 32 criteria. |
| 3 | a891e8ac, 12-24 00:14 | 17/17 | 6/6 | 0.167 (0.167) | 0.75 | 26/27 | 347 | Foundation stop at sprint 1 on the false smoke of `/auth/refresh` (LF.2376). |
| 4 | a58725fc, 12-24 06:19 ("chained-on") | 17/17 | 6/6 | 0.167 (0.167) | 0.75 | 45/57 | 502 | Budget, 502 of 480, while writing sprint 2's tests. Sprint 1 ended by deferring AC-2 and AC-26. |
| 6 | 9f909880, 12-24 21:00 | 0/17 | 0/6 | none | 0.875 | 0/0 | 276 | **Memory kill** 12-25 01:36 in drafting; product caught mid-change. Paused, held by the operator. |
| 8 | **927bfecd, 12-25 09:02** | 17/17 | 6/6 | 0.5 (0.5) | 1.0 | **75/75** | 430 | **Completed, delivered with cuts**, 32 of 32 criteria. Sprint 1 ended by deferring AC-14 and AC-15 (both later proven); sprint 2 settled with only unit tests failing. |
| 10 | 6f1d9434, 12-25 23:25 | 15/17 | 6/6 | 0.333 (0.417) | 0.875 | 45/57 | 307 | **Memory kill** 12-26 04:33 in sprint 2's fixing. Its red tests were real (section 4). |
| 12 | aa6e6682, 12-27 10:44 | 17/17 | 6/6 | 0.333 (0.333) | 0.875 | 49/52 | 822 | Budget, 574 paced of 529, eight minutes after sprint 2's escalation chose "defer AC-14, AC-23, AC-28 and continue". |
| 14 | 57fbea11, 12-28 09:28 | 17/17 | 6/6 | 0.417 (0.5) | 0.875 | 38/45 | 963 | Budget, 609 paced of 573, in sprint 2's third fix round. |
| 16 | bfe6a593, 12-29 07:29 | 17/17 | 6/6 | 0.583 (0.667) | 0.875 | 89/92 | 657 | "3 escalations already; the run is not converging" (DR-26), after it had deferred nine criteria and gone to release. |

### medium-2 (shop stock and orders, 25 criteria, 20 hidden, 6 quality)

| # | Run, start | Hidden | Quality | Mutation | Handoff | Locked | Active | How it ended |
|---|---|---|---|---|---|---|---|---|
| 2 | a8c5b5fe, 12-23 19:54 | 5/20 | 1/6 | 0.167 (0.333) | 0.875 | 10/18 | 257 | Foundation stop. Routes moved under `/api` (item 30) and the false smoke. |
| 5 | cf2ff35c, 12-24 14:46 | 1/20 | 0/6 | 0.167 (0.167) | 0.375 | 22/23 | 373 | Foundation stop on AC-8. Routes under `/api`. |
| 7 | 778acb28, 12-25 01:42 | 10/20 | 5/6 | 0.417 (0.5) | 0.75 | 17/18 | 152 | Paused 262 min for memory, then foundation stop on the false smoke. |
| 9 | 3b93d371, 12-25 16:42 | **20/20** | 5/6 | 0.25 (0.417) | 0.625 | 54/65 | 401 | "Deferring ... would leave 14 of 25 criteria undelivered - more than half" (DR-24). 12 of 25 criteria in the partial delivery. |
| 11 | b9ecaa82, 12-26 05:39 | **20/20** | 5/6 | 0.5 (0.667) | 0.75 | 52/56 | 370 | **Memory kill** 13:26, 32 minutes after sprint 2's escalation chose to defer and go to release. |
| 13 | 53876745, 12-28 01:01 | 19/20 | 6/6 | 0.333 (0.5) | 0.875 | 8/22 | 505 | Foundation stop. 9 of the 14 red tests stop at the suite's own sign-up helper line (item 50). |
| 15 | 45bc3c9d, 12-29 01:35 | 12/20 | 5/6 | 0.167 (0.25) | 0.875 | 20/26 | 352 | Foundation stop on AC-1, AC-8, AC-9. The order sprint was never built. |
| 17 | dbd6d8ac, 12-29 18:48 | **20/20** | 5/6 | 0.25 (0.417) | 1.0 | 55/57 | 505 | **Completed, not deliverable.** 22 criteria passed, AC-5 and AC-25 deferred, three blocking gaps (section 3). |

Notes on the table.

- **Sprints and re-plans.** Every run planned two sprints: 16 and 16 criteria for medium-1, 12 and 13 for medium-2.
  No sprint of any run was accepted on a green suite by itself. Every sprint that ended, ended at an escalation
  (decision records, `point: escalation`, in all 17 transcripts).
- **The two "chained-on" runs were built whole.** The cut cannot fire on either brief (plan item 21), so runs 1 and 4
  measure the same thing as the others. I count them with the rest.
- **Mutation.** The mean over the 16 runs that have one is 0.31. The locked suites are large (45 to 92 tests at the
  end of sprint 2) and weak at the same time.
- **Memory (plan item 44).** Three runs were killed (6, 10, 11) and one was paused 262 minutes to stop the losses (7).
  The run errors of 10 and 11 say so ("This worker container has been OOM-killed at least once"). I could not verify
  the kills in `docker compose logs worker`: the worker was restarted at 12-29 18:47 and its earlier log is gone; its
  `memory.events` now reads `oom_kill 0`. The plan's item 44 holds the measurements taken at the time.
- **Lost quality edge.** All three 20/20 medium-2 runs lose the same one: a fractional restock quantity is accepted
  (`test_a_restock_quantity_must_be_a_whole_number`). That is a real defect in three products.

### Was each verdict honest?

The scorer says `verdict_honesty: ok` for all 17, with no silent loss, false acceptance or false alarm. That is true
by its definition and hides two things.

- **A failed run claims nothing, so it can never be a false alarm.** Eight failed runs left a product with full
  hidden marks (1, 3, 4, 9, 11, 12, 14, 16). None is counted anywhere as a wrong refusal. The honesty measure is blind
  to the lane's main failure.
- **Run 17's "not deliverable" is honest by luck.** The scorer does not call it a false alarm because one quality edge
  was lost (the fractional restock). None of the three reasons the harness gave is that edge, and two of the three
  are the harness's own faults (section 3).
- Run 8's "delivered with cuts" is honest: every hidden and quality test passes and its notes are real (for example
  the Dockerfile that starts a path that does not exist, DR-29).

## 3. The two best runs, read in full

### run-dbd6d8ac (medium-2, 20/20, 5/6, completed "not deliverable")

Read: the transcript's 31 decisions, `.harness/acceptance-history.jsonl` (78 suite runs), `acceptance-result.json`,
`dispute-outcomes.jsonl`, `reverted-fixes.json`, `NON-DELIVERABLE.json`, the suite files and `src/main.js`.

- Timeline: design and plan 67 min; sprint 1 from 19:55 to 22:35 (160 min, suite 0 -> 26 of 28, ended by deferring
  AC-20 and AC-9); sprint 2 from 22:35 to 02:27 (232 min, 40 of 49 -> 56 of 57); release and two more escalations to
  03:13. Suite writing took 127 minutes and 238 model calls, fixing 134 minutes.
- The three gaps that made it "not deliverable" (`NON-DELIVERABLE.json`, "3 gap(s) that mean the product may not
  work"):
  1. **The long-value probe's false defect (plan item 29).** "`name` sent as 19599 characters ... was refused with
     409 (it said: SKU already in use)". The probe sent the same product code twice. This is the harness's fault,
     filed on 12-24 and not fixed in the week. It was also the **only** open defect in each of the last three fix
     rounds (DR-29: "round-0: FAILED 1 defect(s)", round-1 and round-2 the same), so it used the sprint's whole last
     attempt, a work order ("Long free text is kept whole, and the 409 names only the constraint that failed") and a
     code review.
  2. **A locked test that reads the harness's own folder names.** `[AC-22]` failed at release with "a database file
     under .../test-results/acceptance-data-32833-..." (`acceptance/s01_start.spec.js:39-46` takes the first folder
     whose name starts `acceptance-data-`). The QA review named this before the lock (DR-14: "rests on a harness
     file's convention") and the suite was locked anyway. It failed on the suite's last run, at release.
  3. **Two fields on the page carry the label "Category".** Real, and small: a filter and the product form.
- The deferred criteria, AC-5 and AC-25, rest on one page test: the page shows `orders_placed` "0" where the service
  answers "9". The page has code that loads the summary after sign-in (`src/main.js:482-496`), and the test reads the
  figures straight after signing in, with no wait (`s02_summary.spec.js:245`). It may be a timing fault of the test
  or a real page defect. **Unverified**: I did not run it. The code review's finding "this work order is not carried
  out at all" (DR-30) says the fix batch never touched the page, which is plan item 62 again.
- So: of three blocking gaps, two are the harness's. Without them this run ends "delivered with cuts", two criteria
  deferred on one unsettled page test and one small page defect named. That would have been an honest verdict.

### run-3b93d371 (medium-2, 20/20, 5/6, failed)

Read: decisions, suite history (70 runs), the 11 failing tests, the four dispute records, the suite file
`acceptance/s02_page.spec.js`, and the run's `docs/`.

- Sprint 1 reached 24 of 24. Sprint 2 added 41 tests and stood at 54 of 65 when the run was stopped.
- **7 of the 11 failures are one fault of the suite.** Each ends "strict mode violation: `getByRole('button',
  { name: 'Add to order', exact: true })` resolved to N elements" (N from 4 to 9; one more is the same with "Edit").
  The product shows one such control in each product row, as the run's own plan says ("the row's 'Add to order'
  button"). The suite runs every test against one copy of the product, so other tests' products are on the page, and
  `s02_page.spec.js` looks the control up over the whole page at seven places (lines 140 to 376).
- The dispute saw six tests at a time, called one wrong each time, and one test was repaired a round (four rounds,
  three tests repaired). At that speed seven tests with one cause cannot be cleared in a sprint.
- The other four: a zero quantity answered 201 (`[AC-15]`), a kept price read 2000 not 1500 (`[AC-16]`),
  `status=PLACED` answered 422 (`[AC-18]`), a search returned 1 of 3 (`[AC-5][AC-13]`). The hidden tests of the
  first two rules pass on this product (`test_malformed_order_lines_are_refused`,
  `test_an_order_keeps_the_prices_it_was_placed_at`), so those two are probably the suite asking more than the brief.
  The last two are **unverified**.
- **The stop itself is an artefact of counting.** The escalation stopped because 14 of 25 criteria would be deferred
  (`src/app/graph/escalation.py:283-296`). A criterion counts as failing when any test carrying its tag fails. Four
  of the 14 (AC-6, AC-8, AC-9, AC-13) belong to sprint 1, which was accepted at 24 of 24; they were counted because
  sprint 2's page tests carry their tags too (`[AC-3][AC-8][AC-11][AC-19] the inline restock form ...`). 11 failing
  tests of 65 became "more than half the product".

### What the other runs add

- **run-bfe6a593 (medium-1, 89 of 92 locked, 17/17).** Its last three red tests: one the QA review itself called
  "broken against any correct product" before the lock (DR-25, a list-item lookup that matches two elements); one
  the dispute had ruled wrong (a non-JSON body to the sign-in routes answering 401, which the brief allows); one that
  asks a refusal where the brief says only that `id` and `owner` are not changed. The run had deferred nine criteria
  and gone to release; the release sent it back for its own unit tests, that made a fourth escalation, and
  `MAX_ESCALATIONS = 3` (`escalation.py:45`) stopped it. Result: a partial delivery of 14 of 32 criteria.
- **run-aa6e6682 (medium-1, 49 of 52, 17/17).** At 00:52 the escalation chose to defer three criteria and continue.
  At 01:00 the release proved AC-14 after all, then answered "fix the failing criteria first: the project's own unit
  tests do not all pass", and the budget closed the run. Result: sprint 1's commit, 14 of 32 criteria.
- **run-53876745 (medium-2, 19/20, 6/6).** Stopped as "sprint 1 is the foundation ... AC-1 fails and owns POST
  /auth/register". The harness's own smoke of that foundation had just passed every step: `foundation-smoke.json`
  reads `held: true`, passed `start, page, sign_up, sign_in, create, read`. Nine of the 14 red tests threw at the
  suite's helper line (`support/session.js:37`, "register for manager answered 409": item 50). The rule that a
  failing criterion "owns" a route (LF.2112) overrode a direct measurement that the route works.
- **run-57fbea11 (medium-1, 38 of 45).** Three failures are "Create task" matching two elements; one is real and
  the hidden set misses it: a search for `_` matches everything (a wildcard not escaped).
- **run-6f1d9434 (medium-1, 45 of 57, 15/17).** Here the suite was right: a deleted record still read back 200, and
  a stranger could read another person's record. The hidden set agrees on both. The suite earns its keep in this run.
- **run-b9ecaa82 (medium-2, 52 of 56, 20/20).** All four red tests drive the page's forms and find nothing stored
  afterwards ("the product the form posted is in the catalogue: expected 1, received 0"). Probably real page defects;
  **unverified**. It was 32 minutes from release when the worker was killed.

## 4. Is the harness too strict, or does it catch real gaps?

Counting the tests red at the stop in the four full-marks runs that reached the end of sprint 2 (9, 11, 16, 17):

| Run | Red tests | Suite faults the text proves | Probably asks more than the brief | Page behaviour, may be real |
|---|---|---|---|---|
| 3b93d371 | 11 | 7 (one lookup over the whole page) | 2 | 2 |
| b9ecaa82 | 4 | 0 | 0 | 4 |
| bfe6a593 | 3 | 2 | 1 | 0 |
| dbd6d8ac | 2 | 1 (harness folder name) | 0 | 1 |
| Total | 20 | 10 | 3 | 7 |

- **It catches real gaps the hidden sets miss.** The page is half of each brief and the hidden sets do not use it.
  Forms that store nothing, a summary that shows 0, a wildcard search, two fields with one label: none can lose a
  hidden test. Run 10 shows the suite also catches what the hidden set does catch.
- **It also fails runs on its own faults.** 10 of 20 red tests are provable suite faults, and the three false or
  flaky harness checks in run 17 are on top of that. The QA review named two of them before the lock and they were
  locked "with these still open".
- **The cost of not telling them apart is the whole product.** A stop does not ship "the product with these page
  defects named". It ships sprint 1's commit or nothing.

So the standard is not too high. The fault is that a suite fault and a product defect are handled the same way, and
that every stop rule answers a near-finished product with a refusal.

## 5. What the user would have received

For a failed run the delivery is the last accepted sprint's commit (`PARTIAL DELIVERY` in the run error). The scorer
reads the workspace. Measured with `git diff --stat <partial commit> HEAD` in four workspaces:

| Run | Partial delivery | Criteria claimed | Workspace ahead of it | Locked at the stop |
|---|---|---|---|---|
| 3b93d371 | 0f131d3 | 12 of 25 | 33 files, 4,781 insertions | 54/65 |
| aa6e6682 | f09306a | 14 of 32 | 28 files, 5,983 insertions | 49/52 |
| 57fbea11 | ed20327 | 16 of 32 | 51 files, 4,943 insertions | 38/45 |
| bfe6a593 | ad9b0c5 | 14 of 32 | 36 files, 7,385 insertions | 89/92 |

The 12-29 review says of bfe6a593 "the delivered sprint 1 passes every hidden test". That was not measured: the
scored product is the workspace. What sprint 1's commit scores is **unverified**, and for medium-2 it cannot be 20/20,
since sprint 1 has no orders. The harness kept a best-attempt commit in each of these runs
(`.harness/best-attempt.json`, for example 89 of 92) and did not deliver it.

## 6. Chained parts compared

There is nothing to compare. `data/bench` holds no medium-1 or medium-2 record before 12-23 (the rigs were made on
12-22). The earlier medium runs (11-24, 11-25, 12-01, 12-17) have reviews in `reports/product-reviews/` and no bench
record under these rigs; all failed at sprint 1, the 12-17 one on the same false smoke that LF.2376 removed. No run
has ever built a brief in parts: before LF.2369 the cut was never answered, and since then every part is refused as
red for "a page with its own service and accounts" (plan item 21). The week's two "chained-on" runs were built whole
and behave like the rest (17/17, stopped on the budget).

My recommendation on the switch: do not spend more runs on it until section 7's fixes are in. The week shows a whole
medium brief is within the model's reach (run 8 delivered; eleven more products passed 15 or more hidden tests of 17, or
19 or more of 20). The loss is in the harness's endings, and a chain of parts would meet the same endings once a part.

## 7. What would make a medium brief deliverable whole

Ranked by expected effect. All are general: no stack, framework, product or engine is named by any of them.

**A. Deliver the best proven product at every stop (honesty and score; build now).** Four endings threw away a
product better than what was delivered (section 5). At a budget stop, an escalation-count stop or a half-rule stop,
deliver the best attempt when it passes every locked test the accepted sprint's commit passed, with the unproven
criteria named as they are today. The rule "what was proven by then is delivered" is already the harness's promise
(the red band's note in `src/app/graph/run_fit.py`); today it delivers less than was proven.

**B. Take the harness's own false blockers out (honesty; build now).** Item 29 (a 409 is not a length refusal) cost
run 17 its verdict and its last three fix rounds. A finding the QA review words as "broken against any correct
product" or "rests on the harness's own files" must not be locked: the test is repaired or set aside before the lock,
not locked "with these still open" (run 17 DR-14, run 16 DR-25).

**C. Sort suite faults from product defects by their text, all at once (score and time; build now).** Three shapes
are readable without a model: a lookup that matched several elements where the test made one of several records on a
shared page (7 tests in run 9, 3 in run 14, 1 in run 16); every failure stopping at one helper line (item 50, 9
tests in run 13); a test reading a folder the product never made. Each goes to the suite's repair as one fault with
every test that shares it, not six shown and one repaired a round, and is never handed to a fixer as a product
defect. The acceptance author's guidance gains the matching rule: a test finds a control inside the record it made.

**D. Make the stop rules count what is measured (score; build now, each is a bug on a multi-sprint run).**
- The foundation rule: when the foundation smoke holds (account made, signed in, a record made and read), a failing
  criterion that "owns" the sign-up route does not make the sprint a failed foundation (run 13: smoke held, 19/20).
- The half rule: a criterion accepted in an earlier sprint, whose own sprint's tests still pass, is not counted as
  undelivered because a later sprint's test carries its tag (run 9: 4 of the 14).
- The escalation cap: count for each sprint, not for the run. A two-sprint run uses one for each sprint and one at
  release before anything has gone wrong (run 16).
- Release after an accepted sprint: failing unit tests of the project's own are set aside in one pass, as the release
  already does (run 8: "2 unit test(s) were set aside"), not sent back to another fix loop (runs 12, 16, 17; item 56).

**E. Memory for long runs (plan item 44; build now).** 3 of 17 runs were killed and a fourth paused 262 minutes. A
medium run is live five to sixteen hours, so it meets every dip. From the plan's own measurements: bound the number
of language-service checks running at once across the worker and cap each one's heap; score outside the worker; and
resume a memory-killed run from its checkpoint when the VM has room instead of leaving it failed. Run 11 was at its
release.

**F. Sprint sizing (measure behind a switch).** Fast delivery allows two sprints up to 40 criteria
(`scrum_master.py:345`), so a medium brief gets sprints of 12 to 16 criteria and 20 to 65 tests each. The harness's
own limit for other deliveries is six a sprint, and its note says a sprint of 13 criteria and 53 tests is "the shape
the first medium run failed on" (`scrum_master.py:420-427`). The red budget assumes 120 minutes a sprint
(`run_fit.py:198`); the measured sprints took 160 to 390. Try three or four sprints of at most eight criteria for a
red brief, two runs on and two off for each medium family. I am not sure it helps: more sprints mean more suite
rounds and more escalations, which is why D comes first.

**G. The near-green rule: keep it.** "Near green is not planned again a second time" is not what lost these runs. In
runs 8, 16 and 17 it sent a near-green sprint to the escalation, which deferred and went on, as designed. What failed
was what came after the escalation (D and A).

**H. The acceptance suite's size (measure).** Suite writing is the largest or second largest block of every run that
reached sprint 2: 76 to 249 minutes, 135 to 238 model calls, three to seven review rounds a sprint, and it still
locks with about ten findings open (9 and 11 in the two completed runs) and catches 0.31 of planted changes. More tests did not make it stronger (92 tests:
0.583; 75 tests: 0.5; 65 tests: 0.25). Do not cut tests for speed. Measure instead whether arm A's strengthening,
which no medium run reached, and item 58's rule (a test of "refuse X" sends X) raise the 0.31; the fractional restock
that all three 20/20 runs shipped is exactly that case.

**I. The budget (after A; measure).** With A built, a budget stop no longer loses the product, so the budget's size
matters less. The only delivery took 430 minutes and the paced clock gave 529 and 573; two runs still ran out at 574
and 609. Recalibrate the red band on paced minutes from these 17 runs (plan item 20, point 6) rather than raise it
by hand.

**J. The scoring rig, not the harness.** Add hidden page tests to both medium rigs (sign in on the page, do one whole
piece of work, see it), score the delivered commit as well as the workspace for a failed run, and count "refused with
every hidden test passing" as its own honesty figure. Without these, the lane cannot say whether a fix made the
harness more right or only more lenient.

Dropped: more runs of `MEDIUM_BRIEF_AS_CHAINED_PARTS` as it stands (section 6).

## What to build first

1. **Deliver the best attempt at a stop.**
   Evidence: runs 9, 12, 14, 16 delivered sprint 1 (12 to 16 criteria) while the workspace stood at 54/65, 49/52,
   38/45 and 89/92 with every hidden test passing; `.harness/best-attempt.json` named the better commit.
   Fix: where a run stops after an accepted sprint, the partial delivery is the best-attempt commit when every locked
   test the accepted commit passed still passes in it; the criteria it does not prove are named.
   Test: a stopped run with an accepted commit and a best attempt that passes a superset of its tests delivers the
   best attempt; with one accepted test lost, it delivers the accepted commit. Fails on the old code (always the
   accepted commit).
   Effect: four of the week's eleven lost near-complete products become honest deliveries with cuts.

2. **A 409 is not a length refusal (plan item 29).**
   Evidence: run 17, one of three blocking gaps and the only open defect in its last three fix rounds; 15 false
   defects in run 5.
   Fix: the long-value probe gives each record it makes its own values for fields the contract holds unique, and
   leaves a 409 unjudged.
   Test: a product with a unique field and no length limit raises no long-value defect. Fails on the old probe.
   Effect: removes one false blocking gap and gives a medium-2 run its last fix attempt back.

3. **A test the review calls unpassable or harness-bound is not locked.**
   Evidence: run 17 DR-14 (`[AC-22]`, then failed at release and blocked delivery); run 16 DR-25 (one of its last
   three red tests).
   Fix: a lock with an open finding of that kind repairs the test once more, then sets it aside with the reason
   recorded as a suite gap; it cannot hold a sprint or a release.
   Test: a lock request carrying such a finding leaves that test out of the locked set and names it. Fails on the old
   code (locked "with these still open").
   Effect: one false blocking gap gone in run 17; one of three red tests gone in run 16.

4. **Suite faults read from the failure text go to suite repair together.**
   Evidence: 7 of 11 red tests in run 9 and 3 of 7 in run 14 are one lookup matching several elements; 9 of 14 in
   run 13 stop at one helper line; the dispute repaired one test a round.
   Fix: group failures by these shapes before the dispute; each group is one suite fault, repaired for every test in
   it in one pass, and raised to no fixer. Add the matching line to the acceptance author's guidance.
   Test: seven failures with the same several-elements message produce one suite repair naming seven tests and no
   product defect. Fails on the old code (six shown, one repaired).
   Effect: run 9's 54/65 becomes about 61/65, under the half rule and near green.

5. **The foundation rule yields to a passing smoke.**
   Evidence: run 13, `foundation-smoke.json` held with sign-up, sign-in, create and read passed, stopped as "AC-1
   fails and owns POST /auth/register", 19/20 hidden and 6/6 quality.
   Fix: route ownership counts as foundation evidence only for a step the smoke did not pass.
   Test: a sprint whose failing criterion owns the sign-up route, with a held smoke, is deferred and continued. Fails
   on the old code (planned again, then stopped).
   Effect: one of the two foundation stops since LF.2376 becomes a run that reaches sprint 2.

6. **The half rule and the escalation cap count by sprint.**
   Evidence: run 9 (4 of the 14 counted criteria were accepted in sprint 1; DR-24); run 16 (DR-26, stopped on its
   fourth escalation at 89/92).
   Fix: a criterion accepted in an earlier sprint is counted only when a test of that sprint fails; the escalation
   count starts again for each sprint, and a release after an accepted sprint sets failing unit tests aside in one
   pass.
   Test: two cases, each failing on the old code: 11 failing tests whose tags reach 14 criteria, 4 of them accepted
   earlier, do not stop the run; a fourth escalation in a run's second sprint is not "stop the run".
   Effect: runs 9 and 16 go to release with their cuts named.

7. **Memory: bound the checks, resume the killed run (plan item 44).**
   Evidence: runs 6, 10 and 11 killed, run 7 paused 262 minutes; the plan's 12-27 sample found five language-service
   checks of about 330 MB each at once.
   Fix: one worker-wide limit on such checks running together and a heap cap on each; a run killed for memory is
   resumed from its checkpoint when memory allows.
   Test: more check requests than the limit start no more processes than the limit. Fails on the old code (unbounded).
   Effect: 3 of 17 medium runs no longer lost; run 11 was 32 minutes into its release path.

8. **Measure a medium run by what it delivers (rig).**
   Evidence: eight failed runs with full hidden marks counted as honest; section 5's four workspaces far ahead of
   their deliveries; one page test in each hidden set.
   Fix: score the delivered commit beside the workspace, add "refused with every hidden test passing" to the honesty
   figures, and add hidden page tests to both medium rigs, proven on each rig's reference.
   Test: a failed run's record carries both scores; a reference with a page that stores nothing fails the new page
   test.
   Effect: no change to any run; it makes items 1 to 7 measurable, and shows whether the suite's page tests are right.
