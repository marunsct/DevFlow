# Independent review: why medium briefs fail, and the route I would take

2026-12-09. Reviewer: Fable 5.2, read-only. Subject: the owner's medium run (run-9e390449, task management dashboard, 11-29 23:55 to 12-01 15:28 JST, failed in sprint 3) and the harness code as committed today. Builds on `reports/reviews/2026-12-09-fable-product-and-route-review.md` (the small-product review) and `reports/audits/2026-11-24-why-medium-briefs-fail.md`; neither is repeated.

## Summary (10 lines)

1. The run did not fail on size alone. It failed on one contradiction locked into its own suite: a sign-in limit of 20 per 15 minutes that the brief never asked for, a locked test that requires it, and 72 other tests that sign in 78 times from one address on one server.
2. This is the same cause that sank the first medium run on 11-23. The guard built for it (LF.1269, the limit reconciled before the lock) left no record in this run; replayed today on the final suite it finds both collisions. LF.1894-1896 treat the symptom again and do not explain the silence.
3. The page was never served in 30 hours: `main.py` looks for `dist/` one folder too high, and behind that returns bytes through `JSONResponse`. Two one-line faults; every page test failed from sprint 1 to the end.
4. Sprints 1 and 2 were "accepted" with 3 and 4 criteria deferred, including sign-up itself. Nothing later was built on green.
5. The fix loop does not converge at this size: 44 fix stages, 2 marked fixed, 12 gave no answer; 42 defects raised, 1 closed. In sprint 3, 36 measurements over 25 product states never passed more than 36 of 73.
6. Of 39.5 hours, 47% was waiting for a person at three gates; of the 21 active hours about half was fix rounds.
7. Structural: 17 criteria that are really about 9, a cross-cutting criterion ("all endpoints handle errors") owned by sprint 1 before the endpoints exist, 15 specialist items adopted into sprint 1, and one server and one store for a suite that grows each sprint.
8. My route: a walking skeleton that includes the page, the database and the container on day one; six vertical slices; most tests at the API with a fresh store and directly-made accounts; about 80 tests; no rate limit, roles, version header or soft delete.
9. Adopt first: a test-server contract stated before any test is written, a skeleton sprint that may not defer, earlier sprints' tests as a ratchet checked at the lock, and scope held to the brief. Then measure splitting a medium brief into chained small products.
10. Verdict (judgement): today a full delivery is unlikely (about 1 in 7); a partial delivery is now near certain (LF.1939). With the top five changes, perhaps 2 in 5. The cheapest next experiment needs no model.

**Verified versus judgement.** Verified from the copies: every count and timestamp from `.harness/` and `docs/`, the product code read line by line where cited, and a replay of `acceptance/client_limits.py` on the failed suite. Not run: the product and its suites (the copy has no dependency folders). Sections marked "judgement" are opinion. One note on the task framing: LF.2087 records a qwen4 medium run stopped on 12-07 at the whole-run cap after one sprint of four, so medium has been tried once since on another model; I have no material from it.

## Part 1 - Why the run failed

### The numbers (times JST)

| Measure | Value | Source |
|---|---|---|
| Wall time | 39 h 33 min | first and last entries of `decisions.json` |
| Waiting for a person at a gate | 1,117 min (47%): 521 at sprint 1's suite, 579 + 13 at sprint 3's, 4 at the design | DR-16/17, DR-27/28, DR-46/47, DR-49/50 |
| Specification and plan | 72 min, 10 review rounds, 13 gating findings | DR-7 to DR-25 |
| Suite authoring and review | about 248 min (20% of active time); 7 lock versions | DR-26 to DR-55, `acceptance-locks/` |
| Build, test and fix | about 935 min: roughly 240-270 first build, 665 fixing (inferred from the first measurement after each lock) | `acceptance-history.jsonl` |
| Criteria | 17 (13 from the brief's lists, 4 from its constraints); 4 passing at the end, 3 never due, 1 deferred | `acceptance-result.json` |
| Acceptance tests | 22, then 41, then 73; 2,116 lines | same |
| Suite measurements | 112 | `acceptance-history.jsonl` |
| Fix stages | 44: 2 fixed, 2 moved forward, 20 unverified, 8 left open, 7 reverted; 12 used every call without answering | `fix-journal.json` |
| Defects raised / closed | 42 / 1 (9/1, 17/0, 16/0 by sprint) | sprint summaries |
| Product | 2,450 lines Python, 1,270 TypeScript, 624 CSS; unit tests 2,990 lines | file counts |
| Specification words | not measurable: the workspace's `docs/technical_specification.md` is 349 words, 19 empty headings and a leaked tool-call marker | the file |

So fixing took about half of the active time and moved the count twice. Suite work took a fifth. The specification took 6%.

### The chain of events (verified)

1. **A limit nobody asked for entered the plan.** The brief has no rate limit. The sprint plan carries "Rate limiting on register (5/15min) and login (20/15min) ... per IP", from adopted security advice (sprint 1 carries 15 adopted specialist items).
2. **The QA lead made it a locked test, and a person confirmed it.** Finding S1 said no test proves the 429. The gate waited 8 h 41 min; the answer was "implement rate limiting as requested in the brief" (DR-28). The brief does not request it; the gate text did not say so. `zzz_rate-limit.spec.js` was locked: 21 sign-ins must end in 429.
3. **From then on the suite could not be green as a whole.** Replaying `client_limits.collisions` on the final suite with the plan's sentence gives: sign-in called 78 times against 20, sign-up 50 against 5. Either the limiter works and the tests after the twentieth sign-in fail, or it does not and the locked 429 test fails.
4. **Both states appear in the history.** Sprint 2 ended at 36 of 41 with AC-13 (the 429 test) deferred: the limiter was not effective. In sprint 3 it was, and the count sat at 36 of 73 with 22 failures answered 429. The final failures: 22 of 37 on 429, 5 on 422, 4 on 404, 6 other.
5. **File order made it worse.** Playwright runs files alphabetically. `tasks-sprint3.spec.js` sorts before `tasks-ui.spec.js` and `tasks.spec.js`, so sprint 3's new tests spent the sign-ins and passed (AC-3 4 of 4, AC-7 12 of 12) while sprint 2's files failed whole (AC-2, 4, 5, 6: 0 of 19). `tasks.spec.js` caches its one sign-in in a module variable; when that sign-in is refused the cache stays empty and every test retries and fails.
6. **The product could not fix it from its side.** It grew `RATE_LIMIT_LOGIN` and `RATE_LIMIT_BYPASS` variables, but nothing sets them: no ruling told the builder the harness's own variable (`CLIENT_RATE_LIMIT`), because the reconciliation wrote no `.harness/client_limits.json`.
7. **Meanwhile the page never loaded.** `serve_frontend` computes `Path(__file__).resolve().parent.parent.parent / "dist"`, the workspace root, not the project. When that is corrected it would still fail: it returns file bytes through `JSONResponse`, which cannot encode bytes. The final run reports `HTTP 404 for /`. AC-8's two page tests failed in sprint 1 and at the end; the defect is listed several ways in `NON-DELIVERABLE.json`. `TasksCreate.tsx` (216 lines) has no route in `App.tsx`.
8. **Deferral hid all of it.** Sprint 1 ended 13 of 22 with AC-1 (sign-up), AC-13 and AC-17 deferred after 307 active minutes against 234. The foundation rule (LF.1264) holds a deferral only when the sprint passes fewer than half its tests; 59% passed. Sprint 2 deferred four more.

### (a) Causes already fixed by later rows

| Cause | Row | Covers the cause? |
|---|---|---|
| Earlier tests refused 429 once new tests lock | LF.1894 (writers told to sign in once), LF.1895-1896 (three such tests hold a dispute; repair line) | Symptom. It is a prompt rule plus a check at fix time. It does not stop a locked test that needs the limit beside tests that exceed it, and a failed test restarts the Playwright worker, so "once in shared setup" runs again after each failure |
| 14 false "value never given" findings held the sprint 3 lock for 10 hours | LF.1891, LF.1963 | Cause, for that check |
| A testing stage refused reads of lines its summary removed | LF.1860-1861; LF.1862 behind a switch | Mostly; the switch is unmeasured |
| No whole-run bound; nothing delivered on failure | LF.1931-1940, LF.2050, LF.2087 | Yes, for the outcome: a red brief is warned, budgeted and delivered in part. It does not make the run succeed |
| Gates waiting overnight | owner decision 12-01 (the operator decides at once) | Operational, not in code |

### (b) Causes still open

- **The LF.1269 reconciliation was silent and nobody asked why.** It reads four specification sections (`_SECTIONS`); the limit sentence I can verify is in the sprint plan. It also promises "no acceptance test expects a client to be refused", which the QA lead's finding and the gate then overrode. Whether the specification held the sentence I cannot tell from the copy.
- **Advice the brief did not ask for becomes locked behaviour.** Besides the limit: an `X-Task-Version` header, a `team_lead` role, soft delete, tag reuse, a mobile bottom sheet. Each is a place to fail and none is in the brief. PostgreSQL, which the brief does name, has no driver in `requirements.txt`.
- **A sprint others build on may defer its core.** Sign-up was deferred and three sprints of tests sign up.
- **The foundation smoke does not ask for the page.** Its steps are start, sign up, sign in, create, read (`foundation_smoke.STEPS`); its last record here is "not asked".
- **New suite files are not ordered after old ones**, and an earlier passing test that fails at the lock is not checked at the lock.
- **A criterion that spans every endpoint is owned by the first sprint.** AC-13's sprint 1 tests call task routes built in sprint 2 (`dispute-outcomes.jsonl`, sprint "0:0"), so its deferral was certain.
- **The rendered specification is stale.** Written 00:33 JST, approved 01:02 after seven more rounds, never rewritten. Anything reading the file sees nothing.

### (c) Structural causes (judgement, from the evidence above)

- **One server, one store, one address for a suite that grows.** Any shared budget (a limit, a unique name, a count over the whole list) is spent by files that do not know of each other. Small suites fit under such budgets by luck.
- **Seventeen criteria are about nine.** AC-1, 8, 17 are sign-in; AC-2, 9 are task operations; AC-3, 10 are assignment. Duplicates spread one fault over several criteria and several sprints.
- **Fix rounds are judged by a suite that cannot go green.** With an impossible suite, correct fixes look useless and are reverted (7 here).
- **Each sprint pays the whole route again**: authoring, review, lock, repair locks, test rounds, escalation. Four sprints is four chances of a gate, and 7 lock versions.
- **Time budgets end sprints but nothing ends a flat one early.** `STALL_RULE` counts flat attempts, not flat measurements.

## Part 2 - The route I would take (judgement)

### Order of work

A half-page note first, deciding what the brief leaves open: analytics is counts by status, priority and overdue; a reminder is a `remind_at` field and a "due soon" list; collaboration is assigning to another user who then sees the record. No rate limit.

| Slice | Content | Tests written first |
|---|---|---|
| 0. Walking skeleton (the thinnest path through every layer) | `docker compose up` gives PostgreSQL, one migration, the service with `/api/health` and `/docs`, and the built page served at `/` | 1 browser test (the page loads and shows the health answer), 2 API tests |
| 1. Accounts | sign up, sign in, refresh, sign out | about 10 API tests, 1 browser test |
| 2. Records | create, read, update, delete with priority, due date, category, tags as fields of one resource | about 15 parametrised API tests, 1 browser test |
| 3. Assignment | assign; both users see it; a stranger does not | 6 API tests, 1 browser test |
| 4. Search, filter, sort | one table of cases | about 12 rows |
| 5. Analytics | one endpoint, one page | 5 API tests, 1 browser test |
| 6. Error sweep | generated from the OpenAPI document: every route without a token answers 401, with a wrong body 422, in one error shape | 1 parametrised test that grows with the routes |

Slice 0 proves AC-12, AC-15, AC-16 and the bones of AC-14 on the first day. The harness left those to sprint 4, deferred, or never built.

### Keeping earlier slices green

- **Test data builders.** A fixture makes a user in the store and mints its token directly; only the accounts slice signs in over HTTP. No test spends a shared budget.
- **A fresh store per test** (truncate, or a transaction rolled back). No test sees another's records.
- **A test pyramid.** About 60 API tests in process (the whole set runs in seconds), about 8 browser tests, a few unit tests where logic is dense (tokens, the filter builder). The harness has it upside down for this product: every acceptance test goes through one live server.
- **The whole earlier set runs after every change.** A slice is done when all of it is green, and no slice starts on red.

### Stop, and what I would not build

Stop when each line of the brief has a test that fails without it, then delete what nothing uses. Not built: rate limiting, roles, optimistic locking, soft delete, tag reuse rules, design tokens, a bottom sheet. About 900 lines of service, 600 of page, 80 tests.

### Where route and product differ, and why

| Difference | Harness | Why | Adopt? |
|---|---|---|---|
| First deliverable | Accounts with 15 advice items; the page, container and migrations late | Accident: sprints follow the criteria list | Yes: skeleton first |
| Start a slice on red | Allowed by deferral | Guard against a stuck run, set too loosely | Yes: none for the skeleton and accounts |
| Shared test state | One server, one store | Deliberate: a real start is the strongest proof | Keep the real start; give each file its own store and state the test contract first |
| Suite growth | New files beside locked ones, alphabetical | Accident | Yes: order by sprint; check at the lock |
| Scope | Brief plus adopted advice | Deliberate (specialists), unscaled | Hold a red brief to the brief |
| Cross-cutting criteria | One sprint owns "all endpoints" | Accident of numbering | Split by sprint, or generate the sweep |
| Wrong test repaired in seconds | Disputes, caps, gates | Deliberate guard for a small model | Keep (the sibling review's item 1 softens it) |
| Locked suite, mutation, real restart | Present | Deliberate | Keep; better than my route |

## Part 3 - What to adopt (ranked)

Medium runs cost a day. Most items below can be proven on a **replay**: a copy of this run's workspace at its `sprint-2` tag, or the hand-cut small briefs of item 6.

### Adopt now

1. **A test-server contract stated before any test is written.**
   - What: the acceptance start always sets `CLIENT_RATE_LIMIT` (not only after a collision is detected), and the specification's environment constraint says so from the first draft: any limit on calling reads its count from that variable. No locked test may expect a refusal for calling too often unless it uses its own client identity. `limits_in` also reads the sprint plan, the criteria and adopted advice. After every lock, a measured 429 in any test is the contract's fault by rule, before any fixer.
   - Where: `acceptance/client_limits.py`, `graph/acceptance_nodes.py` (`acceptance_review`), the environment constraint in `graph/nodes/specification.py`, `tools/sandbox.py`.
   - Benefit: removes the cause of two of five medium failures. Risk: a brief that truly asks for a limit is tested only through the variable. Measure: 429-answered tests per run (should be zero); replay this suite.
2. **A skeleton sprint that may not defer.**
   - What: sprint 1 of any multi-sprint plan is the thinnest whole path (start, page served, sign-up, sign-in, one record made and read, migration, container file) with no adopted advice. The foundation smoke gains "the page answers with HTML". A failing criterion whose route later tests call (sign-up, sign-in) holds the deferral whatever the pass share.
   - Where: `graph/plan_gate.py`, `graph/foundation.py`, `acceptance/foundation_smoke.py`.
   - Benefit: the page fault would have stopped the run at hour 6, not hour 39. Risk: more runs stop early; with LF.1939 that is a partial delivery with a clear reason. Measure: sprints started on a red foundation (should be zero).
3. **Earlier sprints' tests are a ratchet, checked at the lock.**
   - What: new suite files carry a sprint prefix so they run after earlier ones. When an addition is locked, the earlier files run once with it; a test that passed at the last acceptance and fails now, with the product unchanged, sends the addition back to its author. LF.1895 does this for three or more 429s at fix time; make it any status, any count, at lock time.
   - Where: `acceptance/by_sprint.py`, `_reviewed_and_locked` in `graph/acceptance_nodes.py`.
   - Risk: none I can see; one extra suite run per lock. Measure: regressions first seen in a fix round.
4. **Hold a red or amber brief to the brief.**
   - What: adopted advice that adds behaviour the brief does not name is recorded as "after the brief's criteria" and never enters a locked test. The gate shown to a person quotes whether the brief asks for the thing.
   - Where: advice adoption in `agents/specialists.py` and the plan gate; `graph/escalation.py` for the gate text.
   - Benefit: fewer places to fail; the 12-01 gate answer would have been different. Risk: a thinner product; that is the right trade past the envelope. Measure: adopted items per sprint, locked tests naming no brief line.
5. **Split cross-cutting criteria and merge duplicates.**
   - What: the sibling review's item 8, plus: a criterion about "all endpoints" or "the interface" is due in each sprint only for what that sprint builds.
   - Where: `acceptance/criteria.py`, `acceptance/sprint_scope.py`.
   - Measure: criteria deferred for work not yet built (three here).
6. **Write the specification file again at approval**, and fail the stage when a rendered section is empty. Where: the specification node's writer. Risk: none.

### Needs measuring (each behind a switch)

7. **A medium brief as chained small products. My first design-level pick.**
   - What: at intake, a red brief is cut into two or three briefs, each inside the green envelope: (A) accounts and records as a service, (B) the page over A's frozen interface, (C) analytics and the container. Each runs the proven small route with its own small suite and release. The next is seeded with the last, whose locked suite becomes a held baseline through the existing `acceptance/regression_contract.py`.
   - Why first: the small route passed 26 of 28; part A is the tasks-api family, which delivers 10 of 10. It reuses what is measured instead of stretching what is not.
   - Risk: the cut itself (a model call) and seams between parts. Proxy: cut this brief by hand, run A as an ordinary small run (about two hours), then B seeded on A.
8. **A fresh store per suite file.** The page is built once; the service starts per file with its own `DATA_DIR`. Where: `stacks/packs/_javascript.py`, `_fullstack.py`. Removes shared limits, shared lists and name clashes together. Risk: start time times files. Measure: order-dependence findings, suite seconds.
9. **Stop a flat sprint by measurements, not attempts.** No gain over N distinct product states (25 here) ends the fix round. Where: `graph/stalled_sprint.py`. Proxy: replay the acceptance histories of past runs and count the minutes saved and the gains missed.
10. **`REREAD_AFTER_A_SUMMARY` and `REQUEST_BUDGET_FOR_EVERY_STAGE`** on the sprint-3 replay: no-answer fix stages (12 of 44 here) is the measure.

### Keep

The locked suite and the real start; the best-attempt record; the fit check, confirmation and partial delivery (LF.1931-2050); per-sprint suite writing (LF.1266); the decision log, which made this review possible.

## Part 4 - Verdict (judgement)

- **Today's harness on this brief:** a full delivery about 1 in 7. LF.1894 lowers the odds of the 429 collapse but not to zero, and nothing yet stops a deferred foundation or an unserved page. A partial delivery with an honest notice is near certain, which is a real improvement over 12-01.
- **With items 1 to 5:** perhaps 2 in 5 in 8 to 10 active hours. What still goes wrong: the fix loop's low yield (2 of 44) once several faults stack, and thorough-mode gates on false findings.
- **With item 7:** parts A and B about 2 in 3; the whole brief depends on the seams.
- **Cheapest next experiment, no model, under an hour:** on a copy of this workspace with dependencies installed, set `RATE_LIMIT_BYPASS=1`, remove one `.parent`, return the page with a file response, and run the 73 tests. On 11-24 the same exercise gave 82 of 97. If it gives 60 or more here, the product was three lines from sprint 3, and items 1 to 3 are the whole story for this run. If it does not, the fix loop is the next subject.
