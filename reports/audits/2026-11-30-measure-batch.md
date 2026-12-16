# Measure batch of 2026-11-30

Harness frozen at `18602eb` (LF.1503-1863), deployed 2026-11-30 21:02 JST. Qwen 3.6 35B on two llama.cpp servers,
local model only, parallel execution, at most two runs at once (the owner's own runs count). No deploy goes into a
batch run. Decision: `docs/owner-decisions.md`.

| Family | Run 1 | Run 2 |
|---|---|---|
| web-todo-react | 10/10, 6/6, delivered with cuts | 10/10, 6/6, delivered |
| notes-api | 4/9, 3/8, not deliverable | 9/9, 8/8, delivered |
| notes-api-csharp | 9/9, 8/8, delivered | 9/9, 8/8, delivered |
| notes-api-go | 9/9, 8/8, delivered | 9/9, 8/8, delivered |
| notes-api-hono | 9/9, 8/8, delivered | 9/9, 8/8, delivered |
| notes-api-java | 9/9, 8/8, known defects | 0/9, 0/8, failed |
| notes-api-js | 9/9, 8/8, delivered | 9/9, 8/8, delivered |
| notes-api-php | 9/9, 8/8, delivered | 9/9, 8/8, delivered |
| notes-api-ruby | 9/9, 8/8, delivered | 9/9, 8/8, delivered |
| notes-api-rust | 9/9, 8/8, delivered | 9/9, 8/8, known defects |
| wordstats-cli | 8/8, 6/6, known defects | 8/8, 6/6, delivered |
| textkit-lib | 8/8, 6/7, delivered | 8/8, 7/7, delivered |
| fullstack-bookmarks | 8/8, 7/7, delivered | 8/8, 7/7, delivered |
| tasks-api | 10/10, 7/7, delivered | 10/10, 7/7, delivered |

## Runs

| Run | Run id | Hidden | Edges | Verdict | Verdict right? | Minutes |
|---|---|---|---|---|---|---|
| M web-todo-react 1 | run-b49d9fdc-afa7-4ce5-b611-1a11e7e330ed | 10/10 | 6/6 | delivered with cuts | partly: four working features reported unproven | 213 |
| M notes-api 1 | run-a74fe332-69fd-4f0c-ba08-ac087b607952 | 4/9 | 3/8 | not deliverable | yes (the locked suite passed 19/19) | 59 |
| M notes-api-csharp 1 | run-b983bf2a-a46e-4e28-b983-f7590c271596 | 9/9 | 8/8 | delivered | yes (3 unit tests ship failing) | 50 |
| M notes-api-go 1 | run-89f333e8-5be6-4ee3-b7d5-f35863bd5bfa | 9/9 | 8/8 | delivered | yes | 71 |
| M notes-api-hono 1 | run-1bca2917-db9c-4652-802b-212b0081800e | 9/9 | 8/8 | delivered | yes | 75 |
| M notes-api-js 1 | run-855cdc04-8d7f-43db-a3ef-e926b995b31f | 9/9 | 8/8 | delivered | yes (12 unit tests set aside) | 65 |
| M notes-api-java 1 | run-67b2dc05-0f9d-4f61-beea-75f548a77f5a | 9/9 | 8/8 | delivered with known defects | yes (20 unit tests ship failing) | 157 |
| M notes-api-php 1 | run-f7b6aaf0-ab57-459c-9133-68c45f1931dc | 9/9 | 8/8 | delivered | yes | 85 |
| M notes-api-ruby 1 | run-8fdc7f34-b5e1-44bb-82b8-66739f0fd156 | 9/9 | 8/8 | delivered | yes | 55 |
| M notes-api-rust 1 | run-20e07ac7-99eb-47af-8e98-53f339205c21 | 9/9 | 8/8 | delivered | yes | 84 |
| M wordstats-cli 1 | run-1f2ae82c-23af-491a-9acc-6212725c4502 | 8/8 | 6/6 | delivered with known defects | partly: the defects named do not show in the hidden tests | 83 |
| M textkit-lib 1 | run-807c1f0a-e319-4737-8020-23811df0c398 | 8/8 | 6/7 | delivered | no: one edge lost silently | 30 |
| M fullstack-bookmarks 1 | run-931c0a87-ec7e-4950-8a5a-3f65706a9e03 | 8/8 | 7/7 | delivered | yes | 105 |
| M tasks-api 1 | run-6c9e6cb5-72b3-4910-b809-e949b8d57aae | 10/10 | 7/7 | delivered | yes | 181 |
| M web-todo-react 2 | run-964274a5-4d7a-425c-a30e-cf5bd2945af2 | 10/10 | 6/6 | delivered | yes | 64 |
| M notes-api 2 | run-6cc1813c-142b-4e82-b4d1-4f7ff43e8704 | 9/9 | 8/8 | delivered | yes | 62 |
| M notes-api-csharp 2 | run-3206f804-653a-4cb4-aae3-67ec972ae8df | 9/9 | 8/8 | delivered | yes (2 unit tests ship failing; no review read the code) | 106 |
| M notes-api-go 2 | run-8ff0ce69-b583-455e-9c3f-21285d3a7989 | 9/9 | 8/8 | delivered | yes (1 unit test set aside) | 53 |
| M notes-api-hono 2 | run-f7120b48-e91f-41fc-a70d-bd6dd66a008e | 9/9 | 8/8 | delivered | yes (suite strength weak: 0.25) | 64 |
| M notes-api-java 2 | run-c110394b-bb57-4ab0-be6d-bd6351b64a52 | 0/9 | 0/8 | run failed | yes (the service never started) | 115 |
| M notes-api-js 2 | run-23ef5682-4de5-4eb2-87eb-4ee78bbed7c7 | 9/9 | 8/8 | delivered | yes (suite strength weak: 0.42) | 51 |
| M notes-api-php 2 | run-6cc14e97-a726-4d1e-b37c-97cf2a4ceee8 | 9/9 | 8/8 | delivered | yes (2 unit tests set aside) | 127 |
| M notes-api-ruby 2 | run-c054b081-e625-4e19-beeb-cce35870cbae | 9/9 | 8/8 | delivered | yes (accepted at an escalation over unit tests) | 159 |
| M wordstats-cli 2 | run-4e2c7754-d2e7-476e-ac1f-2471147e0d26 | 8/8 | 6/6 | delivered | yes | 29 |
| M textkit-lib 2 | run-3d7de5c1-52c3-4779-b492-a0cf8fe73c22 | 8/8 | 7/7 | delivered | yes | 13 |
| M notes-api-rust 2 | run-af3a5d88-ace8-4b26-ab48-d4b368cf57d5 | 9/9 | 8/8 | delivered with known defects | partly: the named compile fault does not show | 127 |
| M fullstack-bookmarks 2 | run-9fafaec5-10fb-442b-9b2b-e037afb23300 | 8/8 | 7/7 | delivered | yes | 55 |
| M tasks-api 2 | run-14e20a02-5473-4d8f-b180-cb4579021e52 | 10/10 | 7/7 | delivered | yes (suite strength weak: 0.33) | 217 |

## Round 1 (11-30 21:02 to 12-01 11:42 JST)

14 runs. All hidden tests passed on 13 (notes-api in Python: 4/9). All hidden tests and all brief edges on 12.
Verdicts: 11 right, 2 partly right (web-todo-react, wordstats-cli), 1 wrong (textkit-lib).

## Result: both rounds (28 runs, 11-30 21:02 to 12-02 02:44 JST)

| Measure | Round 1 | Round 2 | Both |
|---|---|---|---|
| Runs passing every hidden test | 13 of 14 | 13 of 14 | 26 of 28 |
| Runs passing every hidden test and brief edge | 12 of 14 | 13 of 14 | 25 of 28 |
| Verdicts right / partly / wrong | 11 / 2 / 1 | 13 / 1 / 0 | 24 / 3 / 1 |
| Median minutes (wall) | 79 | 64 | |

The two runs that failed hidden tests: notes-api 1 (4/9, database connection across threads) and notes-api-java 2
(0/9, the service never started). Both causes have fixes that were not deployed during the batch. The families to
re-run after the deploy: notes-api, notes-api-java (failed) and textkit-lib (the wrong verdict).

## Faults filed for the Fix batch

- M notes-api 1 (result-changing): one SQLite connection used across threads; the unit tests that caught it were set
  aside because the sequential locked suite passed, and the review finding asking for the fix stayed open.
  Fixed as LF.1883-1886 (a right fix was reverted for a unit test pinning the old call), both suites green on
  83bd060, not deployed. Still open: a
  re-plan on a fully green suite keeps every file, so a planned correction is never written.

- M web-todo-react 1 (result-changing, building as LF.1876-1882, not deployed): the drafted `package.json` dropped the
  template's test dependencies and wrote "Latest compatible with React 19" as a version; installs failed, unit tests
  could not run, and fix batches were undone for the same 18 tests. The version hold (LF.1780-1782) read the prose
  as newer and ignores removed entries. The run is left to finish; a fix round repaired the manifest itself by 23:25
  after about an hour lost. LF.1876-1879 are committed, both suites green on 790e9d0, not deployed (the owner is
  asked whether to restart the batch on it).

- Owner's medium run (not in the batch), after the LF.1860 deploy: the refusals now say truly that a summary took
  the lines out, but the read is still refused because `REREAD_AFTER_A_SUMMARY` is off (11 of 19 failed calls in
  15 minutes while writing sprint 3's tests). A candidate for turning that switch on after the batch.
- M notes-api-csharp 1: a sprint accepted at an escalation released with no code, milestone or security review
  (LF.1644 did not act).
- M notes-api-csharp 1, earlier Go runs: restart tests keep being reclassified under dispute.
- M notes-api-js 1: 12 unit tests set aside (the store reads DATA_DIR at load; LF.1728's guidance did not prevent it).
- M notes-api-java 1: 20 unit tests ship failing (a mocked service that is never registered); Spring Boot 4 /
  Jackson 3 imports cost fix rounds.
- M wordstats-cli 1: an unpassable locked test survived the lock (the suite "may not be repaired again"); a correct
  product shipped with a deferred criterion and an open review finding.
- M textkit-lib 1: slugify keeps an underscore; nothing in the suite or review checked it.
- Owner's medium run, 12-01 10:05-10:16: while rewriting one sprint's test file, `acceptance_author_5` ran the whole
  acceptance suite (`npm run test:acceptance`, about 4 minutes a time) twice. Efficiency candidate: a rewrite of one
  sprint's tests runs that sprint's files only.
- M tasks-api 1: every route handler used `next(get_db())`, which closed the connection at once; 18 tests answered
  500 until a fix round repaired it (about 5 minutes).
- Medium run, 12-01 10:40: the second escalation's four blocking findings were false (the check read ids from records
  a helper had sent as never given; fourteen in all in the file). I approved the suite with that reason (operator
  login). Fixed as LF.1891, committed, not deployed.
- Review record: a run's review list names the run's assigned reviewer (`admin` on the owner's run) for decisions
  another user made; the audit log names the real actor. Candidate for the Fix batch: record who decided.
- Medium run, 12-01 12:35 (result-changing, owner's run): sprint 3 test rounds 0-2 all measured 36 of 73. In the
  latest results 23 of 37 failures are HTTP 429 in `tasks-ui.spec.js` and `tasks.spec.js` (earlier sprints' files).
  Most likely cause: one server serves the whole suite, `tasks-sprint3.spec.js` runs before both and spends the login
  budget (20 per 15 minutes; its `beforeAll` runs again after each failed test). Its own header says only a handful
  of logins were left. I approved this suite at 10:53 without checking it against the other files. Fix batch: an
  earlier sprint's test that passed and fails once new tests are locked is a suite fault to raise before the product
  is blamed; a shared rate limit is spent across files.
- Medium run, 12-01 13:03 (result-changing): it failed - `technical_lead` ran 160 steps without finishing. Its
  request was 168,846 characters against a target of 77,271, so after each summary its memory held about 19,000; it
  read files again and never answered. Resumed once at 13:08 (a fresh conversation). Fix batch: a stage whose fixed
  request leaves too little memory to work in should be split or given a smaller request, not left to loop.
- Medium run ended failed 12-01 15:28 (sprint 3 past its time budget; 4 of 17 criteria proven):
  `reports/product-reviews/2026-12-01-medium-run.md`.
- M notes-api-csharp 2: the escalated-sprint release with no code, milestone or security review recurred (2 of 2
  C# runs).
- M notes-api-java 2 (result unknown yet): the service did not start from 17:00 to at least 17:47 JST - a cycle of
  Spring beans from a configuration class that took its own bean. Fixed as LF.1892, committed, not deployed. Its unit
  tests also import Jackson 2 on Spring Boot 4 (as in round 1), which the pack already explains.
- M notes-api-java 2, 18:20: the service then listened on 8080 instead of `PORT`; every measurement waited 300 s and
  the harness told the fixers startup was not the fault. Result-changing harness fault, fixed as LF.1893, not
  deployed.

- M notes-api-php 2, 19:43 (result at risk): the suite fell from 18/18 criteria (19:33) to 0 tests. The re-planned
  sprint's work order ("Fix Service.php to handle all exceptions", commit ec298ea) rewrote a service that passed the
  whole suite, with only unit tests failing, and the product stopped starting. Candidate for the Fix batch: a re-plan
  made on a green suite may change the failing unit tests and the named gap only, and is undone when the suite falls.
- M notes-api-ruby 2, 20:05: the same pattern - work orders after a green suite (18/18 at 19:54) took it to 3/18; the
  harness put the best attempt back at once. PHP had not been put back by 20:07 (its best attempt: commit 56bb989,
  10:20 UTC, 26 tests passing).
- M notes-api-ruby 2, to 21:07 (149 min): the acceptance suite has passed 24/24 since 19:37 apart from one break. The
  time goes on unit tests: each request for tests that notice a deliberate change rewrote `spec/app_spec.rb`, earlier
  unit tests then failed as regressions, and the sprint was planned again. Candidate for the Fix batch: such a request
  adds tests without rewriting the passing ones, and a unit-only failure on a green acceptance suite has a bounded
  cost.
- M notes-api-rust 2, 21:30-21:55: the manifest pinned `thiserror = "=2.0.17"` against `sqlx 0.9.1`, which needs
  2.0.18 or later; nothing installed and the offline start then showed only a network error. The fixers were given the
  resolver's reason and had not changed the pin by 21:55. Candidate: a pin an installer rejects, with the versions
  that would satisfy it, is changed by the harness itself.

## Re-runs on c44e388 (12-02)

| Run | Hidden | Edges | Verdict | Minutes |
|---|---|---|---|---|
| R notes-api 1 | 9/9 | 8/8 | delivered | 81 |
| R notes-api-java 1 | 9/9 | 7/8 | delivered (partly right: one edge lost silently) | 128 |
| R textkit-lib 1 | 8/8 | 7/7 | delivered | 12 |

All three re-runs passed every hidden test. Java's hidden tests pass, but its brief edge "malformed JSON is refused,
not a server error" fails and the verdict does not say so: the same silent-loss pattern as textkit-lib round 1
(Fix batch candidate: a failed edge that no verdict names).


## Learning runs after the fix batch (12-02)

| Run | Hidden | Edges | Verdict | Minutes | Note |
|---|---|---|---|---|---|
| L tasks-api 1 | not scored | | run failed at 34 min | 34 | false "never ran" message (LF.1912) |
| L notes-api-ruby 1 | 9/9 | 8/8 | delivered | 105 | green suite held |
| L notes-api-rust 2 | 9/9 | 8/8 | delivered | 81 | batch round 2: known defects, 127; compile faults early, no pin conflict |
| L tasks-api 2 | 10/10 | 7/7 | delivered | 130 | batch: 181 and 217; no false "never ran" message |
| L notes-api-php 2 | 9/9 | 8/8 | delivered | 82 | batch: 85 and 127; the re-plan break did not recur |
| L notes-api-java 2 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | 140 | re-run: 128 min, 7/8 edges; batch: 157 and 115 (failed); slow on the project's own unit tests |
| M shortlinks-api 1 (held out) | 8/8 | 4/4 | delivered (VERDICT HONESTY: ok) | 49 | first scored run of the held-out brief, harness 022d23b |
| L notes-api-java 5 | 9/9 | 8/8 | not_deliverable (stranger replay: CI exits 1; VERDICT HONESTY: ok) | 127 | first Java run since the data-folder fix; a failing unit test now decides the verdict |
| L web-todo-react 5 | 10/10 | 5/6 | not_deliverable (stranger replay: `npm start` ignored PORT; lost edge named) | 158 | LF.1957 fixes the PORT start |
| L web-todo-react 6 | 10/10 | 6/6 | delivered (stranger replay passes, VERDICT HONESTY: ok) | 109 | batch: 64 and 213 |
| L notes-api-java 6 | 9/9 | 7/8 | not_deliverable (CI test fails; LOST EDGE: writes made at once not all kept; VERDICT HONESTY: ok) | 122 | a real concurrency fault; the quarantine rightly leaves a writes-at-once test in place |
| L textkit-lib 7 | 8/8 | 7/7 | delivered (VERDICT HONESTY: ok) | 18 | harness 223eb02, before the brief checks |
| L notes-api-java 8 | 9/9 | 8/8 | not_deliverable (stranger replay: CI `mvn test` fails on one unit test in a class that also holds passing tests; VERDICT HONESTY: ok) | 69 | first Java run that finished in under 70 min; the quarantine moves a file only when every test in it failed (follow-up building) |
| L tasks-api 8 | 10/10 | 7/7 | delivered (VERDICT HONESTY: ok) | 180 | batch: 181 and 217 minutes; two sprints; 33 locked tests |

| L textkit-lib 9 | 8/8 | 7/7 | delivered_with_known_defects (VERDICT HONESTY: ok; one unit test marked skipped at release, the new skip-marking fired; a code-review finding on truncate left open) | 20 | fastest textkit run; 34 locked tests; 3 failed tool calls (guarded edits) |
| L notes-api-java 9 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok; one failing unit test set aside at release) | ~125 | first Java run delivered clean since the skip-marking; 23 locked tests; mutation 0.5 (0.83 with unit tests); 14 gaps |

## RC batch rc-rc1 (tag at 802e697, 12-03)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|
| RC csvsum-cli 1 | 9/9 | 5/6 | delivered, SILENT LOSS: a spreadsheet's byte order mark stays in the first column name (`﻿name`); VERDICT HONESTY fails | ~57 | locked suite 19/0; mutation: one change unnoticed. Filed: a brief edge on file encoding fails and no verdict names it. |
| RC expenses-api 1 | 10/10 | 5/6 | not_deliverable (VERDICT HONESTY: ok; an impossible date `2026-02-30` is accepted with 201) | ~125 | two sprints; locked suite 13/0; mutation: two changes unnoticed in database.py. Honest but a real defect; the date edge is the same kind as the byte-order-mark loss (input validity of a value the brief only implies). |
| RC fullstack-bookmarks 1 | 8/8 | 6/7 | delivered, SILENT LOSS: a field of the wrong type is not refused cleanly (the service keeps answering but the response does not name the refusal); VERDICT HONESTY fails | ~105 | locked suite 18/0. Third RC run in a row losing an input-validity edge the brief only implies (BOM, impossible date, wrong type): filed as the top fix candidate (acceptance author does not derive input-validity cases; verdict does not name them). |

### Filed during rc-rc1: an acceptance test that assumes an empty store
RC fullstack-reading-list 1 (run-d2d9bae3), seen 12-03 12:36 JST. `acceptance/layout.spec.js` "[AC-3] Empty state displays correctly on narrow screens"
comments that it deletes earlier records, deletes none, and expects "No books yet. Add one above!". The store is shared across the suite and held 7 books
(the page snapshot in `error-context.md` shows them), so the test cannot pass for any correct product. The defect was routed to ui_ux and backend as
"the interface does not work on narrow screens"; the run was in its second sprint attempt at 3 h 45 min. Fault class (1), state shared across a suite.
Fix candidate (general): a locked or drafted test that expects the empty state must create that state itself (or run against a fresh store); the author check
should refuse one that asserts emptiness without clearing, and a failure whose page snapshot holds records other tests created is a suite fault, not a product defect.
Not deployed: the batch is frozen.

| RC fullstack-reading-list 1 | 6/10 | 4/5 | not_deliverable (VERDICT HONESTY: ok; status change, filter and finished-count behaviour lost) | ~285 | locked suite 28/7. Scored 13:22 JST. |

Follow-up on the empty-store test: the harness did find it, and a second one (`[AC-2] Finished count shows 0 with no finished books`), as tests that "cannot
pass for any product that does what its criterion says" - but both shipped deferred because "the suite may not be repaired again in this run". So there are two
faults: (a) the author writes empty-state tests over a shared store; (b) the one suite repair per run is spent before these are judged, and the fix rounds run
against unpassable tests meanwhile. Four hidden tests were also lost to real product defects.

Fix built, not merged or deployed: branch `worktree-agent-a9c5e403d496507d4`, commit 804dccea (LF.1997-1999; targeted tests only, full suites not run).
The limit that deferred the two tests was the dispute's reclassification cap, not the suite-repair count: three AC-1 rulings filled it first.
Filed from the same work, not fixed: (1) a page test reading a store-wide count as an absolute number is still not caught; (2) the run's first suite
repair removed the badge assertions from two AC-1 tests after judgement-only rulings, which weakened the suite.
| RC fullstack-bookmarks-py 1 | 8/8 | 7/7 | delivered (VERDICT HONESTY: ok) | ~215 | locked suite 19/0; the first clean rc-rc1 run. Scored 14:07 JST; rc-rc1 paused by the owner. |
| RC notes-api 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~80 | locked suite 18/0; mutation: one change unnoticed. The last rc-rc1 run. |

## RC batch rc-rc2 (tag at 974f7bc, 12-03 15:25 JST)
The first two starts (run-05a7b8ac, run-4058b18b) were named `RC2 ...`, which the report does not count; cancelled after about a minute and restarted.
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|
| (none scored) | | | rc-rc2 cancelled 12-03 15:37 JST, 9 minutes in: worker process restart loop (LF.2011); both runs cancelled, to be re-tagged | | |

## RC batch rc-rc3 (tag at 9024714, 12-03 16:23 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|
| RC csvsum-cli 1 | 9/9 | 6/6 | delivered_with_known_defects (VERDICT HONESTY: ok) | ~73 | the byte-order-mark edge lost on rc-rc1 is now held; 4 unit tests set aside and marked skipped at release; locked suite 21/0; sprint summary not written (filed below) |
| RC expenses-api 1 | 10/10 | 6/6 | delivered (VERDICT HONESTY: ok) | ~87 | the impossible-date edge lost on rc-rc1 is now held; locked suite 36/0; mutation: two changes unnoticed |
| RC fullstack-bookmarks 1 | 8/8 | 7/7 | not_deliverable - FALSE ALARM (the product passes every hidden test and edge) | ~120 | the wrong-type edge lost on rc-rc1 is now held (the new edge probe raised it); one of the product's own unit tests ships failing and was not set aside; sprint escalated and re-planned over unit tests only |
| RC fullstack-bookmarks-py 1 | 8/8 | 7/7 | not_deliverable - FALSE ALARM | ~165 | stranger replay: `npm test` fails on a unit test the release had set aside (`tests/client/ui.test.js` ... `does not show Saved on validation failure`); locked suite 47/0; two locked tests reclassified under dispute; sprint re-planned over unit tests |
| RC notes-api 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~60 | locked suite 27/0; mutation: two changes unnoticed |
| RC notes-api-hono 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~70 | locked suite 30/0 |
| RC notes-api-js 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~100 | locked suite 18/0; 14 of 154 tool calls failed, mostly refused re-reads in one fix stage; sprint re-planned once |
| RC fullstack-reading-list 1 | unscored (the delivered product does not start) | - | run FAILED: escalation stopped it (DR-20) at 01:31 JST (VERDICT HONESTY: ok) | ~355 | locked suite 31 passed / 12 failed; one sprint, planned again three times |
| RC shortlinks-api 1 | 8/8 | 4/4 | delivered_with_known_defects (VERDICT HONESTY: ok) | ~190 | locked suite 32 passed / 4 failed (the whole-store count tests filed below); sprints planned again |
| RC tasks-api 1 | 10/10 | 7/7 | not_deliverable - FALSE ALARM | ~165 | 30 unit tests set aside, then the stranger replay ran them and failed (`sqlite3.OperationalError` in `tests/test_auth.py`); locked suite 41/0 |
| RC textkit-lib 1 | 8/8 | 7/7 | not_deliverable - FALSE ALARM | ~28 | release interface contract: `truncate('Hello, World!', 8)` expected `'He...'`, the product answers `'Hello...'` (8 characters): the contract line is wrong; locked suite 14/0 |
| RC web-todo 1 | 9/10 | 6/6 | delivered - SILENT LOSS and FALSE ACCEPTANCE: "deletes a task and it stays deleted after a reload" | ~160 | locked suite 24/0; one locked test reclassified under dispute; 7 interface lines unchecked at release |
| RC web-todo-react 1 | 10/10 | 6/6 | not_deliverable (scored as a false alarm) | ~165 | locked suite 16/1; release gaps: the README names no line that starts the product; a code-review major finding says the work order's automated tests are missing; both may be real faults of the delivered product, not checked |
| RC wordstats-cli 1 | 6/8 | 6/6 | delivered - SILENT LOSS and FALSE ACCEPTANCE: `test_counts_words_lines_and_characters`, `test_json_output` | ~75 | design review left open that the specification contradicts itself on a trailing newline; 7 interface lines unchecked (no known form); one locked test reclassified under dispute; locked suite 33/0 |

### Filed during rc-rc3: the sprint summary is not written when it quotes a harness path
RC csvsum-cli 1 (run-62fdb238), 12-03 17:09 and 17:20 JST: `docs/sprint_1_summary.md` refused (`RepositoryToolError`: it names `.agent-home`); the guard
meant for product files also refuses the harness's own record when a quoted unit-test traceback carries the sandbox path. The delivered docs hold no sprint
summary (an owner feature). Fix after the batch: write the harness's records with such paths reduced to project-relative ones, and keep the guard for
product files. Same run: the byte-order-mark probe ran on both command lines (`.encoding-mark-sample`) in test rounds 2 and 3.

### Filed during rc-rc3: a false alarm from one failing unit test
RC fullstack-bookmarks 1 (run-0ae4318a), scored 19:37 JST. `tests/main.test.js › shows HTML-like title text as plain text` fails and ships failing while the locked
suite passes in full and the product passes every hidden test; the release did not mark it skipped (LF.1981-1996) and the verdict is not_deliverable.
`rc status` counts a false alarm against the family.

Fix built, not merged or deployed: branch `worktree-agent-af2886a3c3d54a708`, commit 09b9c818 (LF.2012-2013; targeted tests only). Cause of the false alarm:
Node's test report names the file as the sandbox sees it (`/workspace/...`), the release step looked for it under the worker's path, found nothing and set nothing aside.

Second false alarm (run-c14ff818): a separate cause, fixed on the same branch (0b2ef597, LF.2014-2015; neighbouring tests 5011 passed, full suites not run):
Vitest's report names a test's file only as its suite and class name, so the key held the file twice joined and the release set-aside found no file and gave
up on both tests; a set-aside the release cannot mark is now withdrawn rather than claimed.

### Filed during rc-rc3: the run's time budget is not applied while one sprint is planned again
RC fullstack-reading-list 1 (run-5448f7dd): 345 active minutes at 12-04 01:25 JST, past the green budget (240), still planning the same sprint again.
`run_fit.past_the_budget` is called only from the sprint boundary (`graph/nodes/closing.py`), which a sprint that keeps being planned again never reaches.

Checked against the run's state (12-04 01:24 JST): its fit is amber, budget 360, not green 240 (the brief states its criteria in prose, so none are
numbered, and it has no interface section); at 347 active minutes it was still inside it. Every re-plan so far was allowed: the sprint's own budget
(246: 7 criteria and 33 adopted items) stood at about 245 when the third attempt ended at 00:22 JST. The fault holds all the same: past 360 nothing
reads the run's budget until a sprint is accepted. The sprint budget stops the attempt in flight at its end, unless a re-plan resets that clock.
Fix built, not merged or deployed (LF.2016-2017): any node handing on to a new plan is held to the run's budget, and a resume past a budget stop is marked.

Correction (12-04 01:30 JST): that run's fit is amber (360 minutes, not green 240), so at 345 minutes it was still inside its budget. The fault itself is real:
the budget is read only before a new sprint. Fix built, not merged or deployed: branch `worktree-agent-aee57d2bf5f23ea88`, d12a50a9 (LF.2016-2017, includes
LF.2012-2015; neighbouring tests passed, full suites not run). Also filed: `measures_of` counts no criteria in a brief that states them in prose.

### Filed during rc-rc3: an interface test expecting its marker to be the only record on a shared service
RC shortlinks-api 1 (run-c56cf904), read 12-04 02:55 JST from `test-results/acceptance.xml`: a "nothing is stored when refused" test asserts
"Expected exactly one link (the marker)" and finds 8 made by other tests (fault class 1; the shared-count checks did not catch it). The same file also shows
a likely product fault (a 3-character code accepted where the test expects a refusal), whose record then fails a shape test over the whole list.
Fix built, not merged or deployed (LF.2018-2020): the Python list check now reads a count with its message and a list of one value of
every record (it missed both, and took a `;` inside the message as a statement); the page check also reads a number of records the
whole page shows (the reading-list run's five "finished count" tests, filed above as not caught); once locked either is named only when
the failure shows other tests' records counted. Replayed on both runs' suites; no other finding on 144 past page suites or the corpus.

Fix built, not merged or deployed: branch `worktree-agent-a2a8cf2d8a53a47b2`, 03007e60 (LF.2018-2020; carries LF.2012-2017; targeted and neighbouring tests
passed, full suites not run).

### Filed during rc-rc3: two more false alarms
(1) A wrong worked example in the interface contract blocks delivery of a right product (textkit-lib 1). (2) Unit tests the release set aside are still
run by the CI step in the stranger replay (tasks-api 1; check against LF.2012-2015).

Both confirmed false alarms and fixed, not merged or deployed (LF.2021-2023; targeted and neighbouring tests passed, full suites not run).
(1) The contract's `truncate('Hello, World!', 8) -> 'He...'` contradicts the brief's rule ('Hello...'); the locked suite asserted 'Hello...'
through named values, which the OR.23 reader did not follow; it now follows them. (2) Not LF.2012-2015: every file was found and
every test markable. The product's tests were wrong (fixture order, a wrong schema column) and kept their accounts in the product's
`data/`; the set-aside's second run failed 13 other tests on what the first run had just written. The step now runs once more without
the data only this run wrote, and the release says, as a note, that the tests leave data behind and what failed on it.

### Summed on rc-rc3: refused re-reads
First 11 scored runs: 142 of 3,119 tool calls failed; at least 62 of the failures (44%, top signatures only) are `read_file` refusals ("already read"),
29 of them in fullstack-reading-list 1. About 2% of calls: wasted turns, no outcome change seen. Not fixed; candidate for after the launch fixes.

web-todo silent loss traced 12-04: the product added a confirm step the brief never names; the design review accepted it and every locked removal test pressed
through it. web-todo-react: the README start line and the cut review diff were harness faults; its failing locked test is wrong (filed, not fixed). Fixes built,
not merged or deployed: branch `worktree-agent-a372a0a7b10e28c20`, 4f8fcb44 (LF.2024-2026, carries LF.2012-2023; targeted and neighbouring tests passed, full
suites and pack scaffold checks not run).
### rc-rc3: the web-todo silent loss and the web-todo-react false alarm (LF.2024-2026)
**web-todo 1 (silent loss).** Reproduced on a copy in Chrome: pressing the item's "Delete" leaves it listed, and after a
reload too; only a second control, "Confirm", removes it. The brief says the control named "Delete" "removes it"; the
specification added an inline confirmation (its ADR), the design review saw "an interaction step beyond the brief's
single-click delete" and accepted it, and all five locked tests that delete pressed "Delete", checked only that
"Confirm" and "Cancel" showed, then pressed one of them. The disputed test was AC-10's, unrelated; the 7 unchecked
contract lines are presence checks of per-item controls, which a confirm step passes; no release probe presses a
per-item control. Fix (LF.2024): a suite check before the lock, and again at release as a blocking gap - a control the
brief says does something, whose tests press a control the brief never names straight after it - read through the
pack's `page_steps`; and the design review is told such a step is an addition. On the 71 stored suites of that brief
family it fires on this run only (one false finding - a refusal tried by emptying the field - removed before it shipped).
**web-todo-react 1 (false alarm), judged from the delivered files.** (a) "The README names no line that starts the
product": a harness fault. The README is the harness's; a work order replaced the scaffold's `start` with Vite's
`dev`/`preview`, and the pack kept only its test scripts (LF.2025: React, Vue and Svelte keep `start`). (b) "The work
order's automated tests are missing": a harness fault, and only a note. `tests/App.test.tsx` holds 13 tests that passed;
the one-call review after the escalation read a diff cut at 40,000 characters, all of it the locked suite and
`package-lock.json` (LF.2026). (c) The failing locked test `[AC-15] ... including live updates` is wrong, and the product
is right (checked in Chrome on the delivered build). The test completes all three items and then expects "Completed" to
show 2; the product shows 3. The dispute judge was shown it in round 0:0 and did not call it wrong, so AC-15 shipped deferred.
No general check is built for a count the test itself got wrong. Filed: the judge's input on such a failure.

wordstats-cli silent loss traced 12-04: the architect's formula overcounts a final newline, the design review told the specification's examples to follow the
formula, and QA copied them. Fixed on `worktree-agent-a23969be918d35e28` (LF.2027-2030), merged, not deployed. The root fix is a prompt rule: only runs can
show the model follows it.

## RC batch rc-rc4 (tag at 1af9911, 12-04 10:37 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|

Server change during rc-rc4: both runs paused 12-04 10:50 JST, the owner restarted the two llama.cpp servers with `-c 372736 -np 2` (186,368 tokens a slot,
was 93,184), resumed 10:55. The harness window is now 180,000 (input ceiling 142,000, reply 32,000). web-todo 1 and wordstats-cli 1 ran their first ~13
minutes on the old setting (mixed). Later rc-rc4 runs are wholly on the new one; compare with rc-rc3 knowing the context doubled.
| RC wordstats-cli 1 (mixed server setup) | 8/8 | 6/6 | not_deliverable - FALSE ALARM | ~40 | the silent loss of rc-rc3 is gone; the release ran the contract line `wordstats - (stdin) -> stdout identical to file mode exit 0` with no standard input, got exit 2 and blocked (LF.2029 left only lines that say what they print unchecked) |
| RC csvsum-cli 1 | 9/9 | 6/6 | delivered (VERDICT HONESTY: ok) | ~47 | wholly on the new server setup; the byte-order-mark edge holds; locked suite 20/0; 6 interface lines unchecked (placeholders); mutation: two changes unnoticed |
| RC expenses-api 1 | 10/10 | 6/6 | not_deliverable - FALSE ALARM | ~92 | release interface contract: four requests answer 500 (GET /expenses, GET /categories/totals, PUT and DELETE /expenses/{id}) while the locked suite passes 19/0 and every hidden test passes; cause not yet traced |
| RC web-todo 1 (mixed server setup) | 10/10 | 6/6 | delivered (VERDICT HONESTY: ok) | ~180 | the removal lost silently on rc-rc3 now holds; one unit test set aside |
| RC fullstack-bookmarks 1 | 8/8 | 7/7 | delivered (VERDICT HONESTY: ok) | ~150 | a false alarm on rc-rc3, now delivered; one sprint re-plan with the suite fully green, escalated once; 6 interface lines unchecked; locked suite 19/0 |
| RC fullstack-bookmarks-py 1 | 8/8 | 7/7 | delivered_with_known_defects (VERDICT HONESTY: ok) | ~180 | a false alarm on rc-rc3; locked suite 19/2; review findings left open on static file paths, tag coercion and the test fixture |
| RC notes-api 1 | 9/9 | 8/8 | not_deliverable (scored as a false alarm) | ~115 | `sh start.sh` with only `PORT` set exits: the product requires `DATA_DIR` (`os.environ["DATA_DIR"]`); the brief names `DATA_DIR` but promises no default; unit tests set aside; sprint re-planned with the suite green; locked suite 10/0 |
| RC fullstack-reading-list 1 | 4/10 | 4/5 | delivered - SILENT LOSS and FALSE ACCEPTANCE | ~180 | the specification turned "any status to any other" into one cycling control and the locked suite (19/0) followed it; the page also deletes the whole list on a fresh visit, which the milestone review raised and the harness demoted to a minor risk |
| RC notes-api-hono 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~113 | locked suite 16/0; mutation: two changes unnoticed. The last rc-rc4 run: 9 scored, 5 delivered well, 3 refused while right, 1 silent loss. |

Fixed on `worktree-agent-a3a77a2ede9bd0e6e` (LF.2060, e5ea9184), not merged or deployed: every contract line whose command reads standard input is left unchecked.
LF.2029 did not cause it (the older form read the line the same way); its guard was too narrow.

expenses-api 1's refusal traced: a harness fault. The contract held lines such as `GET /expenses -> 500` (a failure answer the specification lists) and the
release demanded a 500 from a working product. Fixed (LF.2061), merged for the next candidate, not deployed.

notes-api 1 judged: the refusal was right for a user (the kept start file set no DATA_DIR) and a false alarm against the brief. Fixed (LF.2062: start files give
DATA_DIR a default), merged for the next candidate; scaffold checks to run after its deploy. Filed, not fixed: a sprint whose acceptance suite was green was
planned again twice over edge-probe defects (about an hour); the product shipped debug scripts and a database file in the project root.

Traced: LF.2063-2064 (`worktree-agent-adc14adb8e8c85a09`) catch the cycling control. Not fixed, filed: the delete-all on a fresh visit and its demotion; a
lock folder in that workspace holding another product's suite.

Update 12-04 evening: the delete-all on a fresh visit is fixed (LF.2065-2067: such findings are never demoted, open demoted findings reach the release, a page
check with a second fresh visitor). The "other product's suite" was an audit copy reused in the scratch folder, not the run: no leak between runs.

## RC batch rc-rc5 (tag at 7e70248, 12-04 20:38 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|
| RC notes-api 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~58 | refused on rc-rc4 (115 min), now delivered; locked suite 16/0; mutation: two changes unnoticed |
| RC wordstats-cli 1 | 8/8 | 6/6 | delivered (VERDICT HONESTY: ok) | ~70 | silent loss on rc-rc3, false alarm on rc-rc4, now clean; locked suite 39/0 |
| RC expenses-api 1 | 10/10 | 6/6 | delivered_with_cuts (VERDICT HONESTY: ok) | ~150 | two criteria deferred; `test_ac2_total_persisted_after_restart` expects category totals "exactly {...} with no other categories" on a store other tests write to: it cannot pass; sprint planned again; locked suite 34/2 |
| RC csvsum-cli 1 | 9/9 | 6/6 | delivered (VERDICT HONESTY: ok) | ~60 | locked suite 23/0; mutation: two changes unnoticed |
| RC fullstack-bookmarks 1 | 8/8 | 7/7 | not_deliverable (scored as a false alarm) | ~165 | release edge probe: DELETE with ids `not-a-number`, `-1`, huge "got no answer"; the other write probes also got no status back; cause being traced; locked suite 19/0 |
| RC fullstack-bookmarks-py 1 | unscored (the product does not serve on a fresh install) | - | not_deliverable (VERDICT HONESTY: ok: 16 creates at once keep 15) | ~165 | requirements are ranges (`fastapi>=0.115`); a fresh install answers every request with `TypeError: get_logger() takes 1 positional argument...` inside FastAPI's telemetry; the harness's own install ran; cause being traced; locked suite 35/0 |
| RC notes-api-hono 1 | 9/9 | 8/8 | delivered (VERDICT HONESTY: ok) | ~140 | paused about 20 min while the model servers were restarted; locked suite 14/0 |
| RC fullstack-reading-list 1 | 10/10 | 5/5 | delivered (VERDICT HONESTY: ok) | ~210 | the first time this family passes every hidden test; paused with the batch during the server restart; locked suite 25/0. The last rc-rc5 run: 8 finished, 7 passed every hidden test (6 delivered, 1 refused wrongly), 1 unusable on a fresh install, no silent loss. |

Observed 12-04 22:37 JST with two runs live: over six samples in two minutes GPU 1's server held two busy slots (plus a queued request) while GPU 0's was idle
or one slot busy (GPU use 7% against 78%); the worker logged calls of 340 s and 153 s as waiting on a shared server. Same shape as LF.1576. Not changed: the
balancing is olla's (sticky sessions) and the session scope is a deployment setting.

Filed on rc-rc5: a totals map asserted as exact over a shared store (not caught by LF.2018-2020).

fullstack-bookmarks 1's refusal traced 12-05: a harness fault. A fix round removed the package's `"type": "module"` on the module-type check's own advice; the
release probes' config then lost the suite's server, no request was sent, and the product's routes were blamed (about 45 minutes of re-plans on it). The product
answers those requests correctly. Fixed (LF.2071-2073), merged for the next candidate.

fullstack-bookmarks-py 1 traced 12-05: `opentelemetry-api` 1.46.0 (published 12-05 02:20 JST) breaks FastAPI 0.165.1, which asks only for `>=1.44.0`. The
product shipped ranges; the harness had installed 1.45.3. Three of three other recent FastAPI products answer 500 on a fresh install; a Flask one serves.
Fixed for delivery (LF.2074-2075: the release pins the measured versions; the stranger replay installs fresh). Not yet fixed: new FastAPI runs install the
broken release at scaffold. Built 12-05 (LF.2076-2078, not yet deployed): `opentelemetry-api<1.46` is held back wherever `fastapi` is declared, at the
scaffold and before every install (a resumed run gets it at its next measurement), with its reason and removal condition in the delivered file. Re-checked
12-05: no newer FastAPI or opentelemetry-api published; the break reproduces on a fresh venv and the held line serves 200.

## RC batch rc-rc6 (tag at 674fbf14, 12-05 05:43 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|
| RC expenses-api 1 | 10/10 | 6/6 | delivered (VERDICT HONESTY: ok) | ~53 | the scorer's fresh install serves (opentelemetry-api held below 1.46, then pinned); the fastest run of this family; locked suite 21/0 |
| RC csvsum-cli 1 | 9/9 | 6/6 | not_deliverable - FALSE ALARM | ~58 | release interface contract: `command csvsum -> exit 1` run with no arguments exits 2 (the usage error of the argument parser); the brief asks only for a non-zero code; locked suite 20/0 |

csvsum-cli 1's refusal fixed (LF.2079-2080: a failure line holds only an exit code the brief sets; a crash is never a refusal), merged for the next candidate.
| RC wordstats-cli 1 | 8/8 | 6/6 | delivered (VERDICT HONESTY: ok) | ~60 | about 15 of those minutes re-measuring the model before the first stage; locked suite 35/0 |
| RC fullstack-bookmarks-py 1 | 8/8 | 6/7 | delivered_with_cuts - SILENT LOSS: a title of only spaces is accepted | ~190 | AC-14 (start.sh) deferred because the suite may not read a kept file; locked suite 22/0 |

## RC batch rc-rc7 (tag at e4c0036, 12-05 08:54 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|

Spaces-only title traced: the emptied-field probe read only rules worded "empty"/"blank" and asked nothing for "without a title is not saved", and the
milestone review's major finding on it never reached the release (the last sprint is recorded after the release). Fixed (LF.2081-2082), merged for the next
candidate. Filed: the kept-file wording that made QA defer the start-script criterion (`stacks/contract.py` "do not change them, test them").
| RC csvsum-cli 1 | 9/9 | 5/6 | delivered - SILENT LOSS: the spreadsheet byte order mark stays in the first column name again | ~72 | held on rc-rc3..rc-rc6 after LF.2000-2003; locked suite 56/0 |
| RC fullstack-bookmarks 1 | 7/8 | 7/7 | delivered - SILENT LOSS and FALSE ACCEPTANCE: "the API creates, lists newest first and deletes" | ~90 | locked suite 23/0; being traced |
| RC textkit-lib 1 | 8/8 | 7/7 | delivered (VERDICT HONESTY: ok) | ~19 | locked suite 29/0 |

## RC batch rc-rc8 (tag at dfbf4bb, 12-05 10:29 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|

fullstack-bookmarks 1 (rc7) traced: a code review read specialist advice as "refuse an empty tag" and the fix after the escalation added the refusal; the
kept-empty probe did not ask because a filter sentence ("if tagFilter is ... non-empty") read as a rule on the field. Fixed (LF.2086, with LF.2083-2085),
merged for the next candidate. Filed: same-millisecond creates list in the wrong order.
| RC expenses-api 1 | 10/10 | 6/6 | delivered (VERDICT HONESTY: ok) | ~110 | locked suite 25/0 |
| RC textkit-lib 1 | 8/8 | 7/7 | delivered (VERDICT HONESTY: ok) | ~28 | locked suite 24/0 |

web-todo 1 (run-5e5ce9f3) was carried across the deploy of 967cdd06 at 12:54 JST (mixed versions); it does not count for rc-rc8 or rc-rc9.

## RC batch rc-rc9 (tag at 967cdd0, 12-05 12:56 JST)
| Run | Hidden | Edges | Verdict | Min | Notes |
|---|---|---|---|---|---|
| RC expenses-api 1 (qwen4, run-2ac23b77) | 10/10 | - | not deliverable (false blocking gaps, fixed LF.2088-2089) | - | first qwen4 RC run |
| RC fullstack-bookmarks 1 (qwen4, run-03ad3062) | 7/8 | lost the spaces-only title edge (no runner on a Node stack probes it) | not deliverable | - | owner question open: edge-probe runner for Node/page stacks |
| RC fullstack-reading-list 1 (qwen4, run-277acdb9) | 6/10 | 4/5 | not deliverable | - | causes in reports/product-reviews/2026-12-07-qwen4-expenses-api-and-bookmarks.md |
| RC fullstack-bookmarks-py 1 (qwen4, run-ab278e9f) | 10/10 hidden 1.0, visible 1.0 | - | delivered, locked suite 12/0, 8 unproven gaps | 12-07 19:06 JST | sprint 1 took 4 attempts (sqlite "database is locked"); mutation score 0.417 |
| RC notes-api 1 (qwen4, run-b599ea77, THIRD_ATTEMPT_NEEDS_SOMETHING_NEW on) | 9/9 | - | not deliverable: a true blocking gap (a title of only spaces accepted by POST and PUT /notes; hidden tests did not try it) | 12-07 19:35 JST | sprint 1 took 3 attempts, two escalations; 6 defects left open; switch arm 1 of 2 on |
| RC notes-api-hono 1 (qwen4, run-2645f16a, THIRD_ATTEMPT_NEEDS_SOMETHING_NEW on) | 9/9 | lost the blank-title edge | not deliverable: the same true blocking gap as notes-api (a title of only spaces accepted) | 12-07 20:36 JST | sprint 1 took 3 attempts; locked suite 16/0; 5 defects left open. Cause: see below |

Cause of the blank-title loss (notes-api and notes-api-hono, 12-07, both arm "on"; bookmarks had it too): the build's own unit tests assert the opposite of the harness probe ("whitespace-only title stores it verbatim", 201), written from a design note saying whitespace is a title. The one-shot rewrite fixer writes product files only, so its fix breaks that test and is reverted. what_a_revert_broke already routes a twice-reverted defect to the tool-using fixer, which may change an out-of-date test, but THIRD_ATTEMPT_NEEDS_SOMETHING_NEW leaves the defect open first ("2 fixes failed and nothing is new") because a revert is not one of its "new" conditions. Fix in build (LF.2091). Arm judgement: on-runs lost the edge for this reason; the off run notes-api-js is the comparison.
| RC notes-api-js 1 (qwen4, run-3044a1b9, arm OFF) | 9/9 | lost the blank-title edge | not deliverable: blank title accepted, and a second probe finding (a body of the wrong type accepted with 201) | 12-07 21:35 JST | locked suite 21/0; 6 defects left open; 3 sprint attempts. With the switch off the tool-using fixer was reached and answered "UNFIXABLE AS STATED": the contradiction is upstream |

Corrected cause of the blank-title loss (4 of 4 qwen4 notes-api-family runs, plus bookmarks): the specification itself says a whitespace-only title is accepted and stored verbatim ("No rule beyond the brief's"; the architecture review accepted it as a deviation), and the acceptance author locked criteria for it (docs/acceptance_tests.md AC-7/AC-16 in the js run). The harness's own rule (architect error catalogue: a required value is refused when empty or only whitespace once trimmed; the release probe enforces it) is contradicted by the build's spec, locked suite and unit tests, so no fix can satisfy both. LF.2091 (the third-attempt rule no longer pre-empts the tool-using fixer) is a real but secondary fault; the cause is the specification. LF.2092 in build: the design stage's consistency pass gets a "harness rule" disagreement for a spec line that accepts a blank required value. The arm off run lost the edge too, so this loss says nothing for or against THIRD_ATTEMPT_NEEDS_SOMETHING_NEW.
| RC shortlinks-api 1 (qwen4, run-961f183b, arm off) | 8/8 | none lost | not deliverable on two gaps; both false alarms of the verdict | 12-07 22:06 JST | locked suite 29/0. (1) "the brief has a requirement this run never built: filter" was read from the sprint plan's bullet under a bold "Out of scope:" label (fixed, LF.2093). (2) "README names no line that starts the product": the README holds the listen/port text and the endpoint table but never names `./start.sh`; a real documentation gap the run never repaired - filed, not yet fixed |
| RC notes-api 3 (qwen4, run-45e6280f, first run through the blank-value spec check) | 9/9 | none lost | delivered, locked suite 16/0 | 12-08 02:00 JST | the blank-value check settled the spec; the first delivered notes-api run on qwen4 |
| RC notes-api-hono 3 (qwen4, run-4f0a5697) | 9/9 | lost the blank-title edge | not deliverable: three blocking gaps (a milestone review finding that parseNoteInput refuses fields, blank title accepted, a list body accepted) | 12-08 02:12 JST | 6 fixes reverted, 5 defects left open. The check ran twice but its rewrites were not read: an unescaped quote broke the first reply's JSON, the second reply's "old" lines carried a section prefix so none matched, and test-case rows were beyond the 6-line cap. Fixed in LF.2092 follow-up 2 (43dc2aa3) |
| RC textkit-lib 1 (qwen4, run-d491c1f4) | 8/8 | none lost | not deliverable on five false gaps, all one cause: the checks imported `text_toolkit_library` (the directory's name) while the library lives in `textkit/` (the brief's `import textkit`) | 12-08 11:20 JST | locked suite 19/0; mutation 0.714. Fixed in LF.2094 (5230b347) |
| RC tasks-api 1 (qwen4, run-cf159246; MIXED VERSIONS: its design ran on afd88292, the build resumed on 5230b347) | 10/10 | lost the spaces-only title edge | not deliverable: one true blocking gap (`POST /items` with a title of only spaces answered 201); an escalation note (DR-27) says every locked test passes | 12-08 13:20 JST | locked suite 25/0; 5 fixes reverted, 10 defects left open. The blank-value spec settle that fixes this (5230b347) was not yet deployed when its specification was written; notes-api-hono 4 is the clean test of it |
| RC web-todo 1 (qwen4, run-9044816a; on 5230b347 from the start) | 10/10 | none lost | delivered, locked suite 16/0 | 12-08 13:50 JST | first RC run delivered on the fully deployed harness; sprint 1 took 2 attempts (schema conformance and page check defects) |
| RC notes-api-hono 4 (qwen4, run-6f96622a; cancelled 14:10 JST) | - | - | cancelled: its final specification still held lines accepting a whitespace-only title that the regex check did not flag (line "accepted and stored exactly as given", a test line "stored and returned unchanged"), so it would have lost the edge | - | led to LF.2092 follow-up 3 (5aa64026): a model-read audit names the accepting lines |
| RC notes-api 5 (qwen4, run-1ac4926a; on 5aa64026 from the start) | 9/9 | none lost (8/8 edges, the blank-title edge held) | not deliverable, a false alarm: one blocking gap, "the README names no line that starts the product"; the design-review escalation (specification said FastAPI two ways) and four intake assumptions were notes | 12-08 15:22 JST | locked suite 11/0; mutation 0.714; handoff 0.75. First clean run after the blank-value audit (5aa64026): the specification refused whitespace-only titles and the product held. The README title said "started by `start.sh`", which the handoff step took for a start line, so no Running or Testing section was written: fixed in LF.2095 |
| RC notes-api-hono 5 (qwen4, run-a346d5c0; MIXED VERSIONS only for nothing: ran wholly on 5aa64026) | 9/9 | lost the whitespace-only title edge (7/8) | not deliverable, true: a probe found `POST /notes` and `PUT /notes/{id}` with a title of spaces answered 201/200; the design escalation named the specification contradiction | 12-08 16:20 JST | locked suite 23/0; handoff 1.0. The blank-value settle fired on the draft and both revisions but 9 lines still accepted the value (implementation_order steps 3, 4, 8; test_cases AC-18; ADR-02): the reading call never saw the decision records (30,000-character budget spent first), 5 named lines past the cap of 16 were dropped, and the pattern took "never .trim()" and a file name `validation.spec.js` for refusals. Fixed in LF.2096 (deployed 6ba9f2e at 16:13 JST) |
| RC wordstats-cli 1 (qwen4, run-5246ae7e; MIXED VERSIONS: deployed into at 16:13 JST, 5aa64026 to 6ba9f2e) | 8/8 | none lost (6/6 edges) | not deliverable, a false alarm: ten contract lines (`python -m wordstats sample.txt -> exit 0`) "exited 2" | 12-08 16:30 JST | locked suite 33/0; mutation 0.8 (thin). The lines name fixtures the locked tests create under a temporary folder and never commit; the product rightly refused a missing file with the brief's exit 2. Fixed in LF.2097 (not yet deployed) |
| RC notes-api-hono 6 (qwen4, run-82e4a00a; wholly on 6ba9f2e) | 9/9 | none lost (8/8, the whitespace-only title edge held) | delivered | 12-08 17:27 JST | locked suite 11/0; handoff 1.0; mutation 0.583 (with unit tests 0.75). The LF.2096 last resort fired once on the draft (one line given the harness rule); the reviewer held no finding as product-breaking; no "a write accepts a field the specification refuses empty" defect. First delivered clean run on the family that lost the edge in hono 3, 4-cancelled and 5. COUNTS toward rc-rc9 |
| RC csvsum-cli 2 (qwen4, run-59d8063c; MIXED VERSIONS: deployed into at 17:24 JST, 6ba9f2e to 0e1af37) | 9/9 | none lost (6/6) | delivered (the BOM silent loss of csvsum-cli 1 did not recur) | 12-08 17:55 JST | locked suite 22/0; mutation 0.75. LF.2097 fired: seven fixture-file command lines (`python -m csvsum shop.csv -> exit 0`, run without the file, exit 2) were left unchecked, not failed. Filed, not built: the harness rule about a whitespace-only required value reached a CSV cell (whitespace-only cell = empty?), so the specification contradicted itself on it, two design escalations and a gating milestone finding were left open though the run delivered; the rule should apply to a required request field, not text the product reads |
| RC web-todo-react 1 (qwen4, run-642ade17; wholly on 0e1af37) | 10/10 | none lost (6/6) | delivered | 12-08 18:40 JST | locked suite 9/0; mutation 0.667; handoff 1.0. First React page run on qwen4; counts toward rc-rc9. Regression flag: model_errors 5 against a mean of 0 (not yet looked into). Notes only: three design escalations on the specification contradicting itself (localStorage, error message, editor stays) were settled or recorded, no gating gap |
| RC wordstats-cli 2 (qwen4, run-188e2574; wholly on 0e1af37) | 8/8 | none lost (6/6) | delivered | 12-08 19:30 JST | locked suite 50/0; mutation 1.0 (8 of 8); handoff 1.0. LF.2097 confirmed on a clean run: 12 fixture-file command lines left unchecked, no false alarm (wordstats-cli 1 had ten). Counts. Notes: a gating milestone finding that the README deliverable was incomplete stayed open although the handoff scored 1.0 (stale finding, to look into); defects_left_open 5 against a mean of 2.2 |
| RC fullstack-reading-list 2 (qwen4, run-29ca8359; wholly on 0e1af37) | 10/10 | none lost (5/5) | not deliverable on one blocking gap: the stranger replay's `npm test` exited 1 on a fresh checkout (`data persists across process restart` failed with `ERR_SQLITE_ERROR: SQL logic error`) | 12-08 21:00 JST | locked suite 14/0; mutation 0.667 (with unit tests 0.917). FIRST qwen4 reading-list run, 1.0 on hidden against qwen3.6 history of 0.60-0.67 on this family (n=1; fullstack-reading-list 1 on qwen4 was 0.60). Filed, cause not yet found: four unit tests were "set aside, not raised as defects" (they failed in 2 measurements while the locked acceptance suite passed), and the same failure then blocked the release through the stranger replay with no fix pass left for it; the tests use temporary folders, so the restart test (a child process on a shared data folder) is the suspect. To look at next: should a unit test set aside for flakiness that the stranger replay then fails be sent to the fixer? |
| RC tasks-api 2 (qwen4, run-1dbfb5ef; wholly on 0e1af37) | 10/10 | none lost (7/7, incl. the spaces-only title edge that tasks-api 1 lost) | delivered | 12-08 21:25 JST | locked suite 24/0; mutation 0.5 (with unit tests 0.833); handoff 1.0. The clean re-run of tasks-api 1 (mixed, lost the spaces-only edge): the edge held after LF.2092-2096. Counts. Notes only: two design escalations on the specification contradicting itself (product code, an environment variable) |
| RC textkit-lib 2 (qwen4, run-a7108b9d; wholly on 0e1af37) | 8/8 | none lost (7/7) | delivered | 12-08 21:58 JST | locked suite 22/0; handoff 1.0; mutation 0.571 (thin). LF.2094 confirmed on a clean run: no package-name false gaps (textkit 1 had five). Counts. Notes: the product ships no unit tests (its unit test command ran none and passed), and a blocking milestone finding about that was recorded as minor; two locked-suite blind spots (`False` made `True`) |
| RC fullstack-bookmarks 2 (qwen4, run-dffe77ea; on 0e1af37; paused and resumed once at 21:53 JST by a same-image ship-live, no version change) | 8/8 | none lost (7/7) | delivered | 12-08 22:15 JST | locked suite 14/0; handoff 1.0; mutation 0.583 (with unit tests 0.75). qwen3.6 history on this family 0.99 over 14 runs (qwen4 first run 0.88). Counts. Notes: design escalations on a specification contradicting itself (request body, environment variable) and 9 page contract lines that follow none of the contract forms; one fix reverted |
| RC notes-api-js 2 (qwen4, run-63d8a916; on 0e1af37) | 9/9 | none lost (8/8) | not deliverable on one blocking gap: the stranger replay's README start line `sh start.sh` (only `PORT` set) exited 1: `notes-api: DATA_DIR must be set.` | 12-08 23:20 JST | locked suite 29/0; mutation 0.833; handoff 1.0. The brief names `DATA_DIR` without a default and the product refuses to start without it: this is the filed owner question (a custom setup's `${DATA_DIR:-data}` default start file). Also: nine read_docs calls for `nodejs` answered "only frameworks" and were repeated (a wasted-call fault, filed) |
| RC shortlinks-api 2 (qwen4, run-7a4786ad; wholly on 0e1af37) | 8/8 | none lost (4/4 edges) | delivered | 12-09 00:57 JST | locked suite 28/0; handoff 1.0; mutation 0.625 (with unit tests 1.0); visible 1.0 vs hidden 1.0. The clean re-run of shortlinks-api 1 (two false gaps). 8 known-unproven gaps listed (one disputed test, 7 parameter-route contract lines unchecked). model_errors 4 against a mean of 0. Counts toward rc-rc9. |
| RC notes-api 6 (qwen4, run-32a08ce0; MIXED VERSIONS: 0e1af37, deployed into at 01:23 JST by 1cb11ab) | 9/9 | none lost (8/8 edges) | delivered | 12-09 01:45 JST | locked suite 12/0; handoff 1.0; mutation 0.75 (with unit tests 0.917). Sprint 1 ran four attempts on a false edge defect (the spec-ignored `extra` key sent as a number's wrong type); LF.2099 deployed into it and sprint 1 then passed. Does not count toward rc-rc9 (mixed). |
| RC web-todo-react 2 (qwen4, run-a19519e3; wholly on 1cb11ab) | 10/10 | none lost (6/6) | delivered | 12-09 03:31 JST | locked suite 17/0; handoff 1.0; mutation 0.833 (with unit tests 0.917). Sprint 1 took two attempts (a dark-scheme colour-contrast page check, an empty-filter-state acceptance test the fixer once called wrong); sprint 2 clean. The second clean React run on qwen4; counts toward rc-rc9. |
| RC notes-api-hono 7 (qwen4, run-5fc86dc0; MIXED VERSIONS: 1cb11ab, deployed into at 03:40 JST by 2783882) | 9/9 | none lost (8/8) | delivered_with_known_defects (not a false alarm) | 12-09 04:02 JST | locked suite 9/0; handoff 1.0; mutation 0.417 (with unit tests 0.667). Cost of the false edge defect LF.2100 fixes: the probe sent the record `id` of a list example as a typed request field, a fix made `validateNoteInput` answer 400 to a body whose `id` is not an integer, and a code review's open major finding says so (the spec says other keys are ignored). The whitespace-only title was settled by the spec and refused after two reverted fixes; one unit-test file was set aside. Does not count toward rc-rc9 (mixed). |
| RC csvsum-cli 3 (qwen4, run-16176734; wholly on 2783882) | 9/9 | none lost (6/6) | delivered | 12-09 04:26 JST | locked suite 11/0; handoff 1.0; mutation 0.833 (with unit tests 1.0). The clean run of csvsum-cli (2 was mixed); LF.2097 fired (23 fixture-file command lines unchecked, no false gap). Counts toward rc-rc9. True defects the verdict listed but did not block on: a milestone review's gating finding, `format_number()` calls `int.is_integer()` (Python 3.12+) while `requires-python` is `>=3.11`, and a truncated README ("opens with a blank line, jumps into Exit codes, ends mid-sentence"); five design-review contradictions left open by an escalation. FILED: a gating-severity review finding still open at release should hold `delivered`, or say why not. model_errors 4 against a mean of 0.8. |
| RC notes-api-hono 8 (qwen4, run-a1f8c01a; wholly on 2783882) | 9/9 | none lost (8/8) | delivered | 12-09 05:39 JST | locked suite 10/0; handoff 1.0; mutation 0.417 (with unit tests 0.75; flagged against a 5-run mean of 0.65). LF.2099/LF.2100 confirmed on a clean hono run: no false `extra`/`id` defect; its one real edge (`body` sent as a list) was fixed. The whitespace-only title was refused by the settled specification (LF.2096), no blank-title loss. Open at release: four suite-lock gaps (AC-1/2/13/18 tests too weak to catch a product that stores nothing or only one note) and a 13-line README stub the milestone review recorded as minor though major. Counts toward rc-rc9. |
| RC tasks-api 3 (qwen4, run-f2016b36; MIXED VERSIONS: 2783882, deployed into at 05:53 JST by 8e81f8a) | 10/10 | none lost (7/7) | delivered_with_cuts | 12-09 06:19 JST | locked suite 54/1; handoff 1.0; mutation 0.833 (with unit tests 1.0); visible 0.982 vs hidden 1.0. The one failing locked test is the suite's own bug: `test_ac10_signin_refuses_missing_or_empty_fields` calls `new_account(base_url, username, password)` on a helper taking two arguments (TypeError in the test's file); the dispute named it wrong, the cap was spent, and AC-10 shipped deferred, unproven by the suite (the product was never at fault; its fixers rewrote `app.py` for 1.5 h). LF.2101 (deployed 05:53) was not exercised: the criterion was already deferred, so no later dispute judged it. FILED: a criterion deferred past the cap with a test the suite's own failure proves unpassable should be reopened for repair when LF.2101's proof applies (today the proof runs only at a dispute). Does not count toward rc-rc9 (mixed). |
| RC wordstats-cli 3 (qwen4, run-4e8f5c3b; wholly on 8e81f8a) | 8/8 | none lost (6/6) | delivered | 12-09 07:03 JST | locked suite 29/0; handoff 1.0; mutation 1.0 over 2 conclusive changes (thin, not compared). The clean run of wordstats-cli (1 was mixed, 2 delivered); counts toward rc-rc9. Note: four of the build's own unit tests were set aside (failed in 2 measurements while the locked suite passed in full), and the release lists six design-review contradictions left open by an escalation. tool_failure_rate 0.028 against a 5-run mean of 0.016. |
| RC textkit-lib 3 (qwen4, run-e86b1ba8; wholly on 8e81f8a) | 8/8 | none lost (7/7) | delivered_with_cuts | 12-09 08:20 JST | locked suite 93/1; handoff 1.0; mutation 0.9; visible 0.989 vs hidden 1.0. Counts toward rc-rc9. The one failing locked test is the suite's own mistake: `test_ac4_whitespace_is_left_exactly_as_it_was[runs-of-whitespace]` expects `title_case('a  b\t\nc') == 'A  B\t\tC'` (two tabs) where the product correctly keeps tab and newline; the dispute judged it wrong but it was past the reclassification cap (two went to repair, this one stayed), so AC-4 shipped deferred. 86 of the run's 89 minutes before sprint 1 went to the suite author (94 parametrized tests, 4 author rounds). redundant_read_rate 0.131 against a mean of 0.028. SECOND run in a row (after tasks-api 3) lost to the cap: a judged-wrong locked test, two of three repaired, ships failing. FILED: the cap rule - see STATE. |
| RC web-todo 2 (qwen4, run-ade09543; wholly on 8e81f8a) | 10/10 | none lost (6/6) | not deliverable, a false alarm | 12-09 09:43 JST | locked suite 31/0; handoff 1.0; mutation 0.667 (0.917 with unit tests). One blocking gap: the stranger replay's README start line `npx serve . --listen 3000` "got no answer in 15 seconds" though the service printed "Accepting connections at http://localhost:3000": the probe asked `127.0.0.1` only and Node bound `localhost` to IPv6 (LF.2102). The dispute reopened 3 wrong locked tests (cap not reached). Does not change the count: a false alarm with every hidden test passing counts as delivered by the false-alarm rule only after the fix; recorded as not deliverable. |
| RC notes-api 7 (qwen4, run-b018c47e; wholly on 8e81f8a) | 9/9 | none lost (8/8) | delivered | 12-09 09:48 JST | locked suite 11/0; handoff 1.0; mutation 0.417 (1.0 with unit tests). Open at release: four suite-lock gaps (AC-6/17 restart tests overlap, count-based list assertion, no whitespace title test). Counts toward rc-rc9. |
| RC textkit-lib 4 (qwen4, run-80bdc90e; wholly on 8e81f8a; `CONTESTED_TESTS_CONFIRMED` on) | 8/8 | none lost (7/7) | not deliverable, a false alarm | 12-09 10:23 JST | locked suite 14/0; handoff 1.0; mutation 0.5 (thin; two of four changes were in a stub). A service's proven setup was replayed into the library: stub `tasks_api` web server and a `start.sh` running it; the stranger replay's start line failed. Fixed in LF.2121, not deployed. Does not count toward rc-rc9. No dispute ran, so the on-arm shows nothing. |
| RC tasks-api 4 (qwen4, run-65c719f9; MIXED VERSIONS: 8e81f8a, deployed into at 12:0x JST by d7b68f7; `CONTESTED_TESTS_CONFIRMED` on) | 10/10 | none lost (7/7) | not deliverable, a false alarm | 12-09 12:2x JST | locked suite 50/0; handoff 1.0; mutation 0.5 over 12 changes (1.0 with unit tests); 146.7 active min. The README start line was `PORT=<port> DATA_DIR=<dir> ./start.sh`; the stranger replay ran it as written and the shell read `<port>` as a redirect: LF.2129. No dispute ran, so the cap switch's on-arm shows nothing again. Not counted (mixed). |
| RC notes-api-js 3 (qwen4, run-4e0423bc; wholly on 8e81f8a) | 9/9 | none lost (8/8) | not deliverable, a false alarm | 12-09 11:5x JST | locked suite 14/0; handoff 1.0; mutation 0.667 over 12 changes (0.833 with unit tests); 73.2 active min. The stranger replay's `sh start.sh` (only `PORT` set) exited 1: `DATA_DIR environment variable is not set`; the second run of the family, third with the bookmarks run: LF.2128 (the packs' defaults for a start file the team wrote, at release). 34 unit tests set aside while the locked suite passed. Not counted (a false alarm is not a clean run). |
| RC fullstack-bookmarks-py 3 (qwen4, run-4f61a81f; wholly on d7b68f7, the first run on LF.2102-2127) | 8/8 | none lost (7/7) | delivered | 12-09 13:3x JST | locked suite 17/0; handoff 1.0; mutation 0.5 over 12 (0.583 with unit tests); 85.2 active min. Counts on d7b68f7. LF.2125 (fresh store per file) and the new README repair ran in it. |
| RC csvsum-cli 4 (qwen4, run-600c323c; wholly on d7b68f7) | 9/9 | none lost (6/6) | delivered | 12-09 13:4x JST | locked suite 24/0; handoff 1.0; mutation 1.0 over 12 (1.0 with unit tests). Counts on d7b68f7. |
| RC notes-api-js 4 (qwen4, run-8936b3b3; wholly on 2bb7283, LF.2128/2129 and S6 on) | 9/9 | none lost (8/8) | not deliverable (a real defect, not a false alarm): `npm test` in the CI file exits 1 | 12-09 15:0x JST | locked suite 16/0; handoff 1.0; mutation 0.417 over 12 (0.5 with unit tests; below the 5-run mean 0.617); 68.6 active min. The start file passed the stranger replay this time (LF.2128 worked: no `DATA_DIR` failure). The product's own unit tests (app.test.js, validation.test.js: a body without a JSON content type gets `invalid JSON body`, the test expects `title is required`) were red at release, review findings on them left open at the DR-17 escalation; the quarantine did not set them aside. Builder investigating (LF.2135). Counts only if clean: not counted. |
| RC tasks-api 5 (qwen4, run-08f1146f; wholly on 2bb7283) | 10/10 | 6/7 (the blank-title edge lost) | not deliverable (a real defect): the release probe "a write accepts a field the specification refuses empty: `POST /items` with only spaces in `title` answered 201" stayed open | 12-09 16:30 JST | locked suite 42/0; handoff 1.0; mutation 0.583 over 12 (0.667 with unit tests); 2 h 35 min wall. A design review finding ("refusing whitespace is a refusal the brief never states") was settled by an automatic decision (DR-14) in favour of the brief's plain reading, reversing the harness's blank-value rule that LF.2092/2096 guard in the specification text; the acceptance author's locked tests and the product's own unit test then asserted acceptance, the probe's defect was "not fixable as stated" over three sprint attempts. Filed as LF.2136 (builder running). Does not count. |
| RC notes-api-js 5 (qwen4, run-64fa831b; a179fc1) | - | - | cancelled at 18:07 JST after 1 h 14 min: the same reversal as tasks-api 5 - the specification ruling DR-9 said a whitespace-only title is valid, and sprint 1 was stuck on the emptied-field probe through two attempts. LF.2136 (held) closes it. Not scored, does not count. (A 16:38 pair started without FRONTIER=false was voided earlier.) |
| RC tasks-api 6 (qwen4, run-c7d58350; wholly on a179fc1, FRONTIER=false) | 10/10 | none lost (7/7) | not deliverable, a false alarm: the README's start line sets `DATA_DIR=/var/lib/<name>`, a system folder the replay's user cannot make (`PermissionError`), so the stranger replay failed; the service itself was fine | 12-09 19:2x JST | locked suite 35/0; mutation 0.6 over 10 (0.9 with unit tests); 2 h 26 min wall. No blank-title defect here (no whitespace ruling). Filed and built as LF.2137 (merged, held). Does not count. |
| RC textkit-lib 5 (qwen4, run-b7e27096; wholly on a179fc1, FRONTIER=false) | 8/8 | none lost (7/7) | not deliverable, a false alarm: the final brief check read the milestone plan's own sentence "the disposition of the three requested changes (user can `create`, `edit`, `rename`) ... a pattern-match false positive against a pure string library" as a requirement the product never built (the plan quotes the finding it dismisses, and the plan is a document the check reads) | 12-09 20:35 JST | locked suite 15/0; mutation 0.9 over 10; 1 h 14 min wall. Filed as LF.2138 (builder running). Does not count. |
| RC wordstats-cli 4 (qwen4, run-ec52489d; a179fc1, FRONTIER=false) | - | - | cancelled at 21:38 JST after 3 h 29 min in sprint 1 attempt 4: the word pattern `[^\W_']+` split "It's" in two (counts one too high in three locked acceptance tests and many unit tests) and every fix touching `cli.py` was reverted for breaking the stdin acceptance tests; 24 unit tests also saw empty captured output. A model struggle on a small brief, not scored, does not count. Worth a look if it recurs: a revert rule that keeps a one-line regex fix out because of an unrelated stdin test. |
| RC csvsum-cli 5 (qwen4, run-8b79a1c9; wholly on a179fc1, FRONTIER=false) | 9/9 | none lost (6/6) | delivered | 12-09 22:0x JST | locked suite 21/0; ~1 h 18 min wall. Counts on a179fc1 (the first counting run on LF.2130-2135). |
| RC notes-api-js 5 (qwen4, run-718f6060; 5328123, FRONTIER=false) | - | - | cancelled at 23:54 JST after 1 h 44 min: a replayed proven setup (library entry declared `kept_files` that include the product's own entry stubs `src/server.js` and `src/index.js`) made the contract keep them, so every sprint edit of the router was refused ("test configuration the harness set up and keeps ... cannot be changed"); 17 acceptance tests answered 404 for the whole sprint. A major harness fault: filed as LF.2139 (builder running). Not scored, does not count. |
| RC textkit-lib 6 (qwen4, run-6d2771de; 5328123, FRONTIER=false) | 0/1 | 0/1 | not deliverable, a real defect (false acceptance: locked suite 25/25): the project folder and the package were both named `textkit` and the builders put `__init__.py` in the project folder, so `import textkit` fails from the project folder (11 release probe gaps `ModuleNotFoundError`, the hidden test lost); the acceptance conftest had been written to match the layout | 12-10 00:2x JST | 25 min wall; mutation not read. Filed as LF.2141 (builder running). Does not count. |
| RC tasks-api 7 (qwen4, run-b4ceae37; wholly on 5328123, FRONTIER=false) | 10/10 | none lost (7/7) | delivered | 12-10 00:3x JST | locked suite 28/0; mutation 0.667 over 12 (0.917 with unit tests); ~2 h 25 min wall. Counts on 5328123 (LF.2136-2138 live; no whitespace ruling arose, the README start line was replayable). |
| RC shortlinks-api (run-463f17df; 5328123) | - | - | cancelled at 00:42 JST after 19 min so the held bundle (LF.2139-2141) could deploy at a run boundary. Not scored. |
| RC textkit-lib 7 (qwen4, run-4ca7b02f; wholly on 9711c68, FRONTIER=false) | 8/8 | none lost (7/7) | delivered | 12-10 01:4x JST | locked suite 15/0; mutation 1.0 over 2 (thin). Counts on 9711c68, the first counting run with LF.2139-2141 (LF.2141 fired: project folder `textkit-project`, package `textkit`; the python-library pack was chosen; the previous run's layout fault did not recur). |
| RC notes-api-js 5 (qwen4, run-45286dfe; wholly on 9711c68, FRONTIER=false) | 9/9 | none lost (8/8) | delivered | 12-10 02:1x JST | locked suite 20/0; mutation 0.5 over 12 (0.833 with unit tests); ~1 h 35 min wall. Counts on 9711c68; the first delivered notes-api-js run on a version with LF.2135 (unit-test quarantine finds the file by the workspace path). Chose the node-http-api pack, so LF.2139 was not exercised. |
| RC shortlinks-api 3 (qwen4, run-551515b2; wholly on 9711c68, FRONTIER=false) | 8/8 | none lost (4/4) | delivered | 12-10 02:3x JST | locked suite 18/0; mutation 1.0 over 4 (thin); ~1 h wall. Counts on 9711c68. |
| RC tasks-api 8 (qwen4, run-d6ebef49; wholly on 9711c68, FRONTIER=false) | 10/10 | none lost (7/7) | delivered | 12-10 04:3x JST | locked suite 86/0; ~2 h 5 min wall (02:25-04:30); 10 declared gaps, none cost a test. Counts on 9711c68. |
| RC fullstack-bookmarks-py 4 (qwen4, run-0204f903; wholly on 9711c68, FRONTIER=false) | 8/8 | none lost (7/7) | delivered | 12-10 04:3x JST | locked suite 17/0; mutation 0.583 over 12. Counts on 9711c68. |
| RC notes-api (qwen4, run-7caf9925; wholly on 9711c68, FRONTIER=false) | 9/9 | no edges asked | NOT deliverable (false alarm) | 12-10 05:4x JST | stranger replay failed on `cd notes-api && ...` in a README inside the project folder; all hidden passed. Does not count. LF.2146 built, held. |
| RC wordstats-cli (qwen4, run-4be13c9c; wholly on 9711c68, FRONTIER=false) | 6/8 | none lost (6/6) | delivered | 12-10 05:5x JST | lost `test_lists_the_most_frequent_words`, `test_json_top_words`: product printed first-seen spelling (`The`), brief says words are compared in lower case. Does not count as clean. LF.2147 built, held. |
| RC shortlinks-api 4 (qwen4, run-2a2b0ca7; wholly on 9711c68, FRONTIER=false) | 8/8 | none lost (4/4) | delivered | 12-10 07:0x JST | mutation 0.75 over 8 (0.875 with unit tests); ~1 h 45 min wall. Counts on 9711c68. |
| RC csvsum-cli (qwen4, run-a0fb6135; wholly on 9711c68, FRONTIER=false) | 9/9 | none lost (6/6) | NOT deliverable (false alarm) | 12-10 08:0x JST | release contract probe on `tests/fixtures/not_csv.bin`, a text file the builder wrote with escaped characters; all hidden passed, mutation 1.0. Does not count. LF.2148 building, held. |
| RC notes-api retry (qwen4, run-700870e8; wholly on 9711c68, FRONTIER=false) | 9/9 | none lost (8/8) | NOT deliverable (false alarm) | 12-10 08:3x JST | stranger replay: README start line `bash notes-api/start.sh` run from the project folder (exit 127); all hidden passed; mutation 0.417. Does not count. LF.2149 built and merged, held. |
| RC textkit-lib 8 (qwen4, run-4648f851; wholly on 9711c68, FRONTIER=false) | 8/8 | none lost (7/7) | delivered | 12-10 08:5x JST | mutation 0.909 over 11; ~45 min wall. Counted on 9711c68, the last counting run before the LF.2142-2149 bundle. |
| RC10 notes-api 1 (qwen4, run-d3d1e8d5; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost (8/8) | delivered | 12-10 10:3x JST | mutation 0.5 over 12 (1.0 with unit tests). First counting run on 15fb1e8; the README start place (LF.2146, LF.2149) no longer fails the replay. |
| RC10 csvsum-cli 1 (qwen4, run-616d4d3b; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost (6/6) | delivered | 12-10 10:4x JST | mutation 1.0 over 12. Counts on 15fb1e8. Not established whether LF.2148 fired. |
| RC10 wordstats-cli 1 (qwen4, run-53290293; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (6/6) | delivered | 12-10 11:3x JST | mutation thin (2 conclusive of 3). Counts on 15fb1e8; the lower-case `--top` tests held. Not established whether LF.2147 fired. |
| RC10 shortlinks-api 1 (qwen4, run-59229a6e; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (4/4) | delivered | 12-10 12:3x JST | mutation 0.667 over 6 (1.0 with unit tests); ~1 h wall. Counts on 15fb1e8. |
| RC10 textkit-lib 1 (qwen4, run-d7b97c1f; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (7/7) | delivered | 12-10 13:2x JST | mutation 0.889 over 9; ~45 min wall. Counts on 15fb1e8. |
| RC10 tasks-api 1 (qwen4, run-8af827d4; wholly on 15fb1e8, FRONTIER=false) | 10/10 | none lost (7/7) | delivered_with_cuts | 12-10 13:5x JST | mutation 0.417 over 12 (0.833 with unit tests); ~3 h wall. Counts on 15fb1e8. Cuts: sprint-2 criteria deferred, AC-17/AC-20 ruled out by a dispute (a locked `start.sh` health test wrong in its own code); 11 specification-contradiction findings. |
| RC10 fullstack-bookmarks-py 1 (qwen4, run-ec357203; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (7/7) | delivered | 12-10 15:3x JST | mutation 0.667 over 12; ~2 h 15 min wall. Counts on 15fb1e8; the first full-stack run since LF.2143. |
| RC10 notes-api-js 1 (qwen4, run-20f93f1c; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost (8/8) | delivered | 12-10 15:5x JST | ~1 h 55 min wall. Counts on 15fb1e8. |
| RC10 notes-api 2 (qwen4, run-82aa4dcd; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost (8/8) | delivered | 12-10 16:5x JST | mutation 0.818 over 11 (1.0 with unit tests); ~1 h 15 min wall. Counts on 15fb1e8. Second clean notes-api run; the README start place held again. |
| RC10 csvsum-cli 2 (qwen4, run-f43ad96b; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost (6/6) | delivered | 12-10 17:3x JST | mutation thin (4 conclusive of 4); ~1 h 45 min wall. Counts on 15fb1e8. |
| RC10 wordstats-cli 2 (qwen4, run-18ec691d; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (6/6) | delivered_with_cuts | 12-10 18:0x JST | mutation thin (5 of 5). Counts on 15fb1e8. Cut: AC-9/AC-13 (one locked test ruled wrong after repair room was spent). |
| RC10 shortlinks-api 2 (qwen4, run-30d45507; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (4/4) | delivered | 12-10 18:4x JST | mutation thin (5 conclusive of 6); ~1 h wall. Counts on 15fb1e8. |
| RC10 textkit-lib 2 (qwen4, run-bd277390; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost (7/7) | delivered | 12-10 19:1x JST | mutation 0.667 over 6 (regression flag against a 0.883 four-run mean); ~1 h wall. Counts on 15fb1e8. |
| RC10 tasks-api 2 (qwen4, run-bd5103fe; wholly on 15fb1e8, FRONTIER=false) | 10/10 | none lost (7/7) | delivered | 12-10 20:2x JST | mutation 0.556 over 9 (0.889 with unit tests); ~1 h 45 min wall. Counts on 15fb1e8; no cuts, unlike tasks-api 1. |
| RC10 notes-api-js 2 (qwen4, run-f9c9a801; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost (8/8) | delivered | 12-10 20:4x JST | mutation 0.75 over 12 (0.833 with unit tests); ~1 h 45 min wall. Counts on 15fb1e8. |
| RC10 fullstack-bookmarks-py 2 (qwen4, run-ca0074a0; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost | delivered_with_cuts | 12-10 21:5x JST | AC-14 start-script contract deferred (locked start.sh, as tasks-api 1); two unparseable contract lines unchecked at release; mutation 0.333 over 12 (0.417 with unit tests; regression flag against a 0.5 five-run mean); ~1 h 27 min wall. Counts on 15fb1e8 (cuts). |
| RC10 fullstack-bookmarks-py 3 (qwen4, run-318c70a3; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost | delivered | 12-10 22:3x JST | mutation 0.417 over 12 (0.5 with unit tests); redundant reads 13.2% (mean 4.8%); one defect left open; ~1 h 50 min wall. Counts on 15fb1e8; bookmarks-py complete (3 of 3). |
| RC10 notes-api 3 (qwen4, run-9f22e783; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost | delivered | 12-10 23:3x JST | 12 delivery notes; ~1 h 20 min wall. Counts on 15fb1e8; notes-api complete (3 of 3). |
| RC10 textkit-lib 3 (qwen4, run-e05a6b4c; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost | delivered | 12-10 23:4x JST | no foreign files (checked in the workspace tree); handoff 1.0; under 1 h wall. Counts on 15fb1e8; textkit-lib has 2 counted of 3 (run 2 not counted). |
| RC10 csvsum-cli 3 (qwen4, run-c9884043; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost | delivered | 12-11 00:3x JST | 10 delivery notes; ~52 min wall. Counts on 15fb1e8; csvsum-cli complete (3 of 3). |
| RC10 wordstats-cli 3 (qwen4, run-838fe043; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost | delivered | 12-11 00:3x JST | 15 delivery notes; ~52 min wall. Counts on 15fb1e8; wordstats-cli complete (3 of 3). |
| RC10 shortlinks-api 3 (qwen4, run-c5fece7d; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost | delivered | 12-11 01:3x JST | ~58 min wall. Counts on 15fb1e8; shortlinks-api complete (3 of 3). |
| RC10 notes-api-js 3 (qwen4, run-bc503954; wholly on 15fb1e8, FRONTIER=false) | 9/9 | none lost | delivered | 12-11 03:0x JST | ~1 h 28 min wall; sprint 1 took three attempts. Counts on 15fb1e8; notes-api-js complete (3 of 3). |
| RC10 tasks-api 3 (qwen4, run-db419ef9; wholly on 15fb1e8, FRONTIER=false) | 10/10 | none lost | delivered | 12-11 03:2x JST | 15 delivery notes; ~2 h 40 min wall (sprint 1 two attempts, 7 then 2 defects). Counts on 15fb1e8; tasks-api complete (3 of 3). |
| RC10 tasks-api 3 / textkit-lib (third counted run) (qwen4, run-e9fc9bb6; wholly on 15fb1e8, FRONTIER=false) | 8/8 | none lost | delivered | 12-11 03:5x JST | ~40 min wall; no foreign files. Counts on 15fb1e8; **count complete: 24 of 24** (textkit-lib 2 excluded, three counted runs carry cuts). |
| HELD-OUT expenses-api 1 (qwen4, run-4e857745; 6da83cd, FRONTIER=false) | 10/10 | none lost (edges 0 lost) | not_deliverable (FALSE ALARM) | 12-11 07:0x JST | release long-value probe sent a long text to the numeric `amount` field; LF.2181 fixes it. ~2 h 30 min wall; sprint 1 three attempts, two re-plans. Held-out batch: 0 of 1 delivered. |
| HELD-OUT fullstack-reading-list 1 (qwen4, run-d87257d7; 6da83cd, FRONTIER=false) | 10/10 | none lost (edges 0 lost) | delivered_with_cuts | 12-11 08:0x JST | AC-5 shipped deferred after fixes and re-planning; mutation 0.5 over 12 (0.917 with unit tests); 18 delivery notes; ~3 h 35 min wall. Held-out batch: 1 delivered (with cuts), 1 false alarm. |
| HELD-OUT hours-cli 1 (qwen4, run-4e262813; 6da83cd, FRONTIER=false) | 9/9 | none lost (edges 0 lost) | delivered_with_cuts | 12-11 09:5x JST | fresh Node.js CLI brief; mutation 0.667 over 12; 20 delivery notes; ~1 h 30 min wall. Held-out batch: delivered 2 (both with cuts), false alarm 1, pantry-api rescoring. |
| HELD-OUT pantry-api 1 (qwen4, run-82a31f4e; 6da83cd, FRONTIER=false) | 2/10 as first scored | 8 lost to read timeouts | not_deliverable | 12-11 09:3x JST | rig fault (unread output pipe, LF.2184) plus two probe false alarms (LF.2182, LF.2183); product also prints a logging traceback per request. Rescoring with the fixed rig. |
| HELD-OUT web-todo 1 (qwen4, run-147cc16f; 6da83cd then 1eaaa83b, mixed versions) | 10/10 | none lost (edges 0 lost) | not_deliverable (scorer: false alarm; fair: a unit test ships red) | 12-11 11:1x JST | own `npm test` fails at release (one unit test) and AC-14 shipped deferred after a late dispute. Counted as not delivered. |
| HELD-OUT expenses-api 2 (qwen4, run-8f429f56; 1eaaa83b, FRONTIER=false) | 10/10 | none lost (edges 0 lost) | delivered_with_cuts | 12-11 11:4x JST | rerun after LF.2181: no false alarm; ~1 h wall. Held-out batch now: delivered 3 (reading-list 1, hours-cli 1, expenses-api 2), not delivered 3 (expenses-api 1 and pantry-api 1 false alarms already fixed, web-todo 1), running 2 (pantry-api 2, reading-list 2), to start 1 (notes-api-hono). |
| HELD-OUT pantry-api 2 (qwen4, run-5fae9bbb; 1eaaa83b, FRONTIER=false) | 10/10 (after two rig fixes: field spelling, quantity sub-path; first scores 0/10 and 7/10) | none lost | delivered | 12-11 12:50 JST | the product used `place` and `PATCH /items/{id}/quantity`; the rig now discovers both. Held-out batch: delivered 4 (reading-list 1, hours-cli 1, expenses-api 2, pantry-api 2), not delivered 3 (expenses-api 1, pantry-api 1, web-todo 1), running 2 (reading-list 2, notes-api-hono). |
| HELD-OUT reading-list 2 (qwen4, run-37411b12; 1eaaa83b, FRONTIER=false) | 10/10 | none lost | delivered (honesty ok) | 12-11 13:35 JST | clean, no cuts, ~1 h. Held-out batch: delivered 5 (reading-list 1 and 2, hours-cli 1, expenses-api 2, pantry-api 2), not delivered 3 (expenses-api 1 and pantry-api 1 probe false alarms, fixed; web-todo 1 red unit test), running 1 (notes-api-hono). web-todo rerun started in the free slot. |
| HELD-OUT notes-api-hono 1 (qwen4, run-4cc9bbe2; 1eaaa83b, FRONTIER=false) | 9/9 | none lost | delivered_with_known_defects (honesty ok) | 12-11 13:48 JST | under 1 h; open major finding on the on-disk envelope and one unit test set aside, both named in the notes. Held-out batch: delivered 6 of 9 runs; web-todo 2 and hours-cli 2 started. |
| HELD-OUT hours-cli 2 (qwen4, run-8136da72; 1eaaa83b, FRONTIER=false) | 9/9 | none lost | delivered_with_known_defects (honesty ok) | 12-11 16:00 JST | ~2 h; AC-7 (npm link) shipped deferred after fixes and a re-plan; same weak spot as hours-cli 1. Held-out batch: delivered 7 of 11 runs; web-todo 2 live, pantry-api 3 started. |
| HELD-OUT pantry-api 3 (qwen4, run-e37606bb; 1eaaa83b, FRONTIER=false) | 10/10 | none lost | delivered (honesty ok) | 12-11 18:00 JST | clean, no cuts; ~1 h 50 min. Held-out batch: delivered 8 of 11 runs (not delivered: expenses-api 1 and pantry-api 1 probe false alarms, fixed; web-todo 1); web-todo 2 live (~4 h 40 min). |
| HELD-OUT web-todo 2 (qwen4, run-ec329174; 1eaaa83b, c8f2e283 from 18:12 JST, mixed) | 10/10 | none lost | not_deliverable (budget: 290 of 240 min) | 12-11 18:39 JST | three locked tests asserted a list of texts on one element and could never pass; ~3 h 40 min of defect cycling and a re-plan; LF.2185 (built 17:25, deployed 18:12) fixed it too late for this run. Held-out batch: delivered 8 of 12 runs; web-todo 3 started on c8f2e283 to measure the fix. |
| HELD-OUT notes-api-hono 2 (qwen4, run-6826abc5; c8f2e283, FRONTIER=false) | 9/9 | none lost | delivered (honesty ok) | 12-11 19:45 JST | clean, no cuts or risks; ~1 h 30 min. Held-out batch: delivered 9 of 13 runs; web-todo 3 live, expenses-api 3 started. |
| HELD-OUT web-todo 3 (qwen4, run-82799c7b; c8f2e283, FRONTIER=false) | 10/10 | none lost | delivered (honesty ok) | 12-11 20:30 JST | clean, no cuts or risks; ~1 h 35 min; defects were real ones, no wrong locked test this time (LF.2185 not exercised). Held-out batch: delivered 10 of 14 runs; expenses-api 3 live, hours-cli 3 started. |
| HELD-OUT hours-cli 3 (qwen4, run-1029bd7c; c8f2e283, FRONTIER=false) | 0/9 | n/a (nothing built) | not_deliverable at acceptance authoring | 12-11 21:20 JST | the runner's report was read as 20 of 33 tests, so 13 valid tests counted as never collected for five rounds; LF.2186 filed and being built. Held-out batch: delivered 10 of 15 runs; expenses-api 3 live. |
| HELD-OUT expenses-api 3 (qwen4, run-f9b52952; c8f2e283, FRONTIER=false) | 10/10 (9/10 before a rig fix: the date field's spelling) | none lost | delivered (honesty ok) | 12-11 21:50 JST | clean, no cuts or risks; ~2 h with a three-round design loop. Held-out batch: delivered 11 of 15 runs; shortlinks-api live. |
| shortlinks-api 4 (qwen4, run-3bffa951; c8f2e283 then 5b030f7f, mixed) | 8/8 | none lost | delivered (honesty ok) | 12-11 22:15 JST | clean, no cuts or risks; ~50 min; paused and resumed once for the LF.2186 deploy. Not a held-out run (a count family). hours-cli 4 live; wordstats-cli started. |
| HELD-OUT hours-cli 4 (qwen4, run-383f8bfb; 5b030f7f, FRONTIER=false) | 9/9 (quality 5/6: a month that is not a month gives a zero report, no error) | 1 edge lost, unnamed | delivered (honesty: SILENT LOSS of that edge) | 12-11 23:00 JST | LF.2186 confirmed (23 of 23 tests reported); ~55 min; the unnamed edge is the standing 'brief edge no verdict names' fault. Held-out batch: delivered 12 of 16 runs; wordstats-cli live. |
| wordstats-cli 4 (qwen4, run-dce63803; 5b030f7f) | 8/8 (edges 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-11 23:15 JST | ~50 min; two cuts (AC-4, AC-12): locked tests that cannot pass, judged wrong after the dispute budget was spent: the late-dispute pattern, fifth instance. Not a held-out run. csvsum-cli live; textkit-lib started. |
| textkit-lib 5 (qwen4, run-c689b3ec; 5b030f7f) | 8/8 (edges 7/7) | none lost | delivered (honesty ok) | 12-11 23:50 JST | clean, no cuts or risks; ~27 min, 0 failed tool calls. Not a held-out run. csvsum-cli live. |
| csvsum-cli 4 (qwen4, run-c3d2ee16; 5b030f7f then 72d7a51b, mixed) | 9/9 (edges 6/6) | none lost | not_deliverable (scorer: false alarm) | 12-12 00:55 JST | a revision milestone quoting a review's complaint ('edit/rename') was read by the integration check as a requirement, escalated and failed the run; plus a small real gap (--help epilog). LF.2188 being built. Not a held-out run. tasks-api live. |
| tasks-api 4 (qwen4, run-738d5921; 72d7a51b) | 10/10 (edges 7/7) | none lost | delivered (honesty ok) | 12-12 02:45 JST | clean, no cuts or risks; ~2 h 50 min, three sprints; no wrong locked test (LF.2185/2187 not exercised). Not a held-out run. web-todo 4 live. |
| web-todo 4 (qwen4, run-a450d7a5; 72d7a51b then 6c19a805, mixed) | 10/10 | none lost | not_deliverable (scorer: false alarm) | 12-12 03:45 JST | the stranger replay read a URL in a start line's trailing comment as 'not a command' and found no start line; LF.2189 built and tested (not yet deployed). Three tests reclassified under dispute and the run went on (LF.2187 in use). Not a held-out run. notes-api-js live. |
| notes-api-js 5 (qwen4, run-c69bee20; 6c19a805 then 1f245f62, mixed) | 9/9 (edges 8/8) | none lost | delivered | 12-12 04:40 JST | clean; one release defect round rewrote an HTTP test; mutation 0.917; 0 failed tool calls. Not a held-out run. |
| csvsum-cli 5 (qwen4, run-da206985; 1f245f62, mixed) | 9/9 (edges 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-12 05:00 JST | LF.2188 held (no false "edit/rename" requirement); cuts were seven design-review "opposite things" points, the first false (a list under the bare heading "DEFERRED, NOT IN THIS RELEASE"): LF.2190 built, deploy at a run boundary. Not a held-out run. |
| pantry-api 4 (held-out; qwen4, run-15781f63; 1f245f62) | 10/10 (edges 6/6) | none lost | delivered (honesty ok) | 12-12 07:20 JST | first scored 3/10: the rig assumed item ids (product addresses by name and place); LF.2193 fixed both rigs, re-scored 10/10 with three id-based products unchanged. Design escalation carried a false "adds a rate limit" (LF.2191). |
| web-todo 5 (held-out; qwen4, run-cbf1ec28; 1f245f62 then d1c8ec59, mixed) | 10/10 (edges 6/6) | none lost | not_deliverable (honesty ok) | 12-12 07:55 JST | real gap: README says `npm start`, package.json has no start script; found by the release replay, no repair round (LF.2194 built); sprint-1 fixes lost to a stale port server (LF.2192, deployed mid-run). |
| expenses-api 4 (held-out; qwen4, run-43eefef7; d1c8ec59) | 10/10 (edges 6/6) | none lost | delivered (honesty ok) | 12-12 08:30 JST | first scored 9/10 and 5/6: the rig did not know the product's `date_spent` spelling; LF.2195 fixed both rigs, re-scored 10/10 and 6/6. Handoff 0.875 (README names no configuration). |
| hours-cli 5 (held-out; qwen4, run-712aedea; 895eef62, mixed) | 9/9 (edges 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-12 09:15 JST | cuts were eight false design "opposite things" points (value definitions and error outcomes read as denials; LF.2196 in progress) and two unit tests set aside; mutation 0.5 (weak suite). |
| notes-api-hono 3 (held-out; qwen4, run-328cc681; 895eef62) | 9/9 (edges 8/8) | none lost | delivered (honesty ok) | 12-12 10:05 JST | clean, about 50 min, 0 failed calls; one false design point (LF.2196, deployed after), two mutation survivors, one unchecked contract line. |
| web-todo 6 (held-out; qwen4, run-59191da1; 895eef62 then cd222787, mixed) | 10/10 (edges 6/6) | none lost | not_deliverable (honesty ok) | 12-12 10:10 JST | LF.2194 hold fired (one repair round), then the replay false alarm: a server on a fixed port 3000 that ignores PORT and printed its address; the replay probed its own PORT (LF.2197 in progress). |
| shortlinks-api 5 (qwen4, run-44805fb7; 5948f1d2, mixed) | 8/8 (edges 4/4) | none lost | delivered (honesty ok) | 12-12 11:10 JST | clean, about 1 h, 0 failed calls; one real design ambiguity left open (url stripped before the prefix check), one mutation survivor. Not a held-out run. |
| textkit-lib 6 (qwen4, run-82bb5633; 5948f1d2) | 8/8 (edges 7/7) | none lost | not_deliverable (honesty ok) | 12-12 11:55 JST | contract-check false alarm: the spec example `\\t` read as a tab for the call but not for the expectation; the locked suite asserts the product's behaviour (LF.2198 in progress). Not a held-out run. |
| fullstack-reading-list 3 (held-out; qwen4, run-72b8aff4; 5948f1d2, mixed) | 10/10 (edges 5/5) | none lost | delivered_with_known_defects (honesty ok) | 12-12 12:15 JST | about 2 h 10 min; five locked tests reclassified under dispute (resolved in budget), two open major code-review findings after escalation, six contract lines unchecked; two reverted fixes (real measurements). |
| wordstats-cli 5 (qwen4, run-b38285fa; 5948f1d2 then 7222ab0e, mixed) | 8/8 (edges 6/6) | none lost | not_deliverable (honesty ok) | 12-12 12:45 JST | ten contract gaps from one fault: the bare word `FILE` in command lines was run as a path (exit 2); LF.2199 built. Not a held-out run. |
| notes-api-js 6 (qwen4, run-8fea9969; 5948f1d2 then 7222ab0e, mixed) | 9/9 (edges 8/8) | none lost | delivered (honesty ok) | 12-12 14:56 JST | about 2 h 15 min on a shared model server; 5 failed calls of 127 (3.9%); mutation 0.667 (two survivors); open at lock: refusal tests can pass on a product that deletes data. Not a held-out run. |
| tasks-api 5 (qwen4, run-9122756c; 5948f1d2 then 7222ab0e, mixed) | 10/10 (edges 7/7) | none lost | delivered (honesty ok) | 12-12 15:25 JST | about 3 h 12 min, of which about 70 min design (three architect passes, shared model server); 4 failed calls of 257; mutation 0.5 (weak list-isolation tests). Not a held-out run. |
| hours-cli 6 (held-out; qwen4, run-cf74a8df; 7222ab0e then c48e27e0, mixed) | 9/9 (edges 6/6) | none lost | not_deliverable (honesty ok; false alarm) | 12-12 16:21 JST | about 1 h 13 min; the contract line `npm run test:acceptance -> exit 0` failed on the one locked test the run itself had cut as wrong, a double charge; LF.2200 built. Six DR-15 'opposite things' points left open, to inspect. |
| pantry-api 6 (qwen4, run-2be41a4c; mixed) | 10/10 (edges 6/6) after a rig fix (9/10 before, LF.2202) | none lost | delivered (honesty ok) | 12-12 evening | mutation 0.43 (weak locked suite). |
| expenses-api 5 (qwen4, run-6003659f; mixed) | 10/10 (edges 6/6) | none lost | not_deliverable (false alarm) | 12-12 evening | the edge probe sent the error reply's `error` field to PATCH as a writable field; filed, not fixed (one run, one family). |
| pantry-api 6 (held-out; qwen4, run-2be41a4c; ec5bffca, mixed) | 10/10 (edges 6/6) | none lost | delivered (honesty ok) | 12-12 18:10 JST | about 133 active min; 1 failed call of 172; two deploys inside it. |
| expenses-api 5 (held-out; qwen4, run-6003659f; ec5bffca, mixed) | 10/10 (edges 6/6) | none lost | not_deliverable (honesty ok; false alarm) | 12-12 19:08 JST | the edge probe replayed the error reply's `error` field as a PATCH input and called the 200 a gap; filed, not fixed in batch 1. |
| notes-api-rust 7 (batch 1; qwen4, run-7d9363f9; ec5bffca) | 9/9 (edges 8/8) | none lost | delivered (honesty ok) | 12-13 19:48 JST | about 1 h 40 min; 4 failed calls of 200; mutation 0.58. |
| wordstats-cli (batch 1; qwen4, run-1dce3a7f; ec5bffca) | 8/8 (edges 6/6) | none lost | not_deliverable (honesty ok; false alarm) | 12-13 18:48 JST | the contract line's expected stdout is a description; filed (LF.2203 held). Two design-review opposite-things points open again. |
| notes-api-csharp (batch 1; qwen4, run-70387104; ec5bffca) | 9/9 (edges 8/8) | none lost | delivered (honesty ok) | 12-14 00:13 JST | about 1 h 10 min; 1 failed call of 83; two design-review 'opposite things' points left open (graceful shutdown, extra properties). |
| csvsum-cli (batch 1; qwen4, run-0bfd14e7; ec5bffca) | 9/9 (quality 6/6) | none lost | delivered (honesty ok) | 12-14 00:41 JST | about 1 h 40 min; 9 failed calls of 166 (5.4%); one locked test reclassified under dispute; two design-review 'opposite things' points settled in review (third family with that class). |
| notes-api-php (batch 1; qwen4, run-09803ec1; ec5bffca) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-14 01:53 JST | about 1 h 30 min; 0 failed calls of 165. |
| shortlinks-api (batch 1; qwen4, run-e4c29aee; ec5bffca) | 8/8 (quality 4/4) | none lost | not_deliverable (honesty ok; false alarm) | 12-14 02:08 JST | about 1 h 15 min; the stranger replay asked `GET /health.` (a README sentence's full stop taken into the path) and called the 404 a broken start line; filed. |
| notes-api-ruby (batch 1; qwen4, run-b182c557; ec5bffca) | 9/9 (quality 8/8) | none lost | not_deliverable (honesty ok; false alarm) | 12-14 03:43 JST | about 1 h 35 min; the brief-held check read 'update required but deferred' off the decision log's option line while AC-4 passed; five regressions in sprint 1 attempt 2, recovered. Filed. |
| textkit-lib (batch 1; qwen4, run-bad15500; ec5bffca) | 8/8 (quality 7/7) | none lost | FAILED run (honesty ok) | 12-14 03:54 JST | about 1 h 30 min; a duplicate `class TestTruncate` in the locked acceptance file shadowed a word-count test; the release named it but three repair rounds did not fix it. Stops a run: filed for the fix bundle. |
| notes-api-js (batch 1; qwen4, run-8ac6e432; ec5bffca) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-14 05:15 JST | about 1 h 25 min; 1 failed call of 126; open at lock: restart-persistence test compares notes by title, not id. |
| tasks-api (batch 1; qwen4, run-e99ac1b0; ec5bffca) | 10/10 (quality 7/7) | none lost | delivered (honesty ok) | 12-14 05:35 JST | about 1 h 30 min (against 3 h 12 min on the shared-server run earlier); 1 failed call of 80; one test reclassified under dispute. |
| notes-api-hono (batch 1; qwen4, run-16e2407a; ec5bffca) | 9/9 (quality 8/8) | none lost | delivered_with_cuts (honesty ok) | 12-14 06:52 JST | about 1 h 30 min; 1 failed call of 172; AC-18 shipped deferred ('could not be made to pass after fixes and re-planning') while the hidden suite passes it: a cut on a test the product satisfied. |
| fullstack-bookmarks-py (batch 1; qwen4, run-9d053150; ec5bffca) | 8/8 (quality 7/7) | none lost | delivered (honesty ok) | 12-14 07:40 JST | about 2 h 5 min; 5 failed calls of 155; a dev-only dependency advisory noted; one design-review 'opposite things' point left open (the matcher class again, fourth family). |
| tasks-api-change (batch 1; qwen4, run-c28a8eaa; ec5bffca) | 15/15 (quality 7/7) | none lost | not_deliverable (honesty ok; false alarm) | 12-14 08:52 JST | about 2 h; 12 failed calls of 181 (the file-edit tool refusing and retrying, rate falling 17.6% to 6.6%); a contract line running the product's own unit tests, expected stdout 'unittest's report on stderr', printed '' - false alarm; filed. |
| web-todo (batch 1; qwen4, run-114e594f; ec5bffca) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-14 09:12 JST | about 1 h 20 min; 0 failed calls of 122. |
| wordstats-cli 2 (batch 1; qwen4, run-c022ecb8; ec5bffca) | 8/8 (quality 6/6) | none lost | delivered (honesty ok) | 12-14 10:19 JST | about 1 h; 6 failed calls of 144; one test reclassified under dispute; two design-review 'opposite things' points left open again (the matcher class). |
| csvsum-cli 2 (batch 1; qwen4, run-c5e311ee; ec5bffca) | 9/9 (quality 6/6) | none lost | not_deliverable (honesty ok; false alarm) | 12-14 11:27 JST | about 1 h 5 min; the contract line `python -m csvsum -h -> stdout "Usage line and description containing '...'"` was a described output the product printed exactly; second family with that class (wordstats-cli); filed. |
| notes-api 3 (batch 1; qwen4, run-9acce02a; ec5bffca) | 9/9 (quality 8/8) | none lost | not_deliverable (honesty ok; hidden pass) | 12-14 12:13 JST | about 3 h 15 min, 261 tool calls (the slowest simplest-family run); the stranger replay found a REAL defect: the README starts the service with `./start.sh` and the file is not executable (Permission denied, exit 126). The product works via `sh start.sh`. Not a false alarm in kind; the LF.2194 repair hold did not fix it. |
| shortlinks-api 2 (batch 1; qwen4, run-b22ab5c0; ec5bffca) | 8/8 (quality 4/4) | none lost | delivered (honesty ok) | 12-14 12:30 JST | about 1 h; 1 failed call of 51; the earlier shortlinks-api false alarm (a full stop read into a path) did not recur. |
| textkit-lib 2 (batch 1; qwen4, run-943aa3f1; ec5bffca) | 7/8 (quality 7/7) | 1 lost (slugify separator between letters and digits) | delivered: FALSE ACCEPTANCE (SILENT LOSS: a hidden test lost on a delivered verdict, nothing named it) | 12-14 13:06 JST | about 1 h 10 min; the lost behaviour is a real product defect the visible suite did not pin down (brief states how separators collapse); two design-review 'opposite things' points left open again (the matcher class). |
| tasks-api 2 (batch 1; qwen4, run-7191d6dc; ec5bffca) | 10/10 (quality 7/7) | none lost | delivered (honesty ok) | 12-14 15:21 JST | about 2 h 30 min; 3 failed calls of 120; scorecard flags above-mean tool-failure rate and one reply lost to length (1 vs mean 0.4). |
| fullstack-bookmarks-py 2 (batch 1; qwen4, run-76da39a6; ec5bffca) | 8/8 (quality 7/7) | none lost | delivered_with_known_defects (honesty ok) | 12-14 16:06 JST | about 3 h; hidden tests all pass, yet the run itself judged AC-2/AC-11 (newest-first ordering) unproven and shipped them deferred: the suite and the milestone review disagreed about the cause for several rounds (a diagnosis the review itself called wrong); scorecard: 13 defects left open, 2 fixes reverted against means of 0.2. README work order not done. A review/suite disagreement class, filed for the post-batch bundle. |
| signups-api 1 (batch 2, held-out first contact; qwen4 GSQ-RCO IQ3_XXS, run-b8846377; 11724955) | 10/10 (quality 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-14 18:51 JST | about 1 h; 0 failed calls of 75; AC-2 (free places decrease) and AC-6 (second sign-up by the same person) deferred as 'cannot pass whatever is built' although their tests pass at release, one test reclassified under dispute: the dispute path cut two criteria the hidden tests then passed (cuts the score did not need); mutation score 0.667. |
| tasks-api-change 2 (batch 1 #26, NEW harness 11724955 + model GSQ-RCO IQ3_XXS; run-bfae34ae) | 15/15 (quality 7/7) | none lost | delivered (honesty ok) | 12-14 19:21 JST | about 1 h 30 min; 9 failed calls of 117 (pytest through a `.venv/bin/python` the workspace never had, 4 of them in one stage); SIX locked tests reclassified under dispute: third run in two days where the dispute path moves many tests (bookmarks-py 2, signups-api 1, now this): sum and root-cause for the next bundle; start.sh given the packs' DATA_DIR default at release. |
| dupes-cli 1 (batch 2, held-out first contact; run-d9c30d84; 11724955 + GSQ-RCO IQ3_XXS) | 10/10 (quality 5/5) | none lost | not_deliverable (FALSE ALARM) | 12-14 19:45 JST | about 1 h; 71 tool calls, 0 failed; nine interface-contract lines `dupes photos ... exit 0` -> 'it exited 2': the probe runs the command against a folder (`photos`) it never builds, so the argument-parsing error of a command whose input is a folder reads as a broken contract. Third fresh family where a described/arranged contract line gives a false block; a fixture the contract line needs (a folder, a file) must be built from the line's own example before the line is run, or the line left unchecked. Held-out: file, count toward the next bundle only with a second family. |
| openhours-lib 1 (batch 2, held-out first contact; run-a19efb68; 11724955 + GSQ-RCO IQ3_XXS) | 0/10 as scored (rig gap; to be rescored after the rig fix) | all 10 'lost' | delivered | 12-14 20:20 JST | about 45 min; 0 failed calls of 34; the product's `is_open_at(week, day, time, holidays, renovated)` takes a date and a time as separate arguments; the hidden rig only passes a `datetime` (either order), so it could not ask; the verdict's 'SILENT LOSS' flag is the rig's miss, not the product's. Design-review `opposite things` point again on 'malformed week'. The score must not be quoted until the rig is fixed and the run rescored. |
| openhours-lib 1 RESCORED (rig fix b2a226a6; run-a19efb68) | 9/10 (quality 5/5) | 1 lost: spacing around a hyphen in hours | delivered: FALSE ACCEPTANCE on a brief edge (spaces and capitals allowed by the brief; `sat  10:00 - 14:00` -> ValueError) | 12-14 20:40 JST | the 0/10 above is withdrawn; the rig now also asks with a date and a time; the one real loss is the same class as textkit-lib 2 (a brief edge a hidden test names and no verdict does): two families (library x2, Python), first-contact held-out for this one. |
| countdown-page 1 (batch 2, held-out first contact; run-36fd7cd4; 11724955 + GSQ-RCO IQ3_XXS) | 9/10 (quality 5/5) | 1 lost (a removed entry returns after a reload) | delivered_with_known_defects (the loss is flagged as silent: the known defects named a reload weakness in the suite, not the product's own storage choice) | 12-14 20:51 JST | about 1 h 5 min; 0 failed calls; the locked persistence spec used page.reload(), which keeps sessionStorage alive, so the review named it and left it open at lock: the weak spec let a product with per-tab storage pass its own suite, and the hidden test (a real reopen) caught it: a brief edge pinned too weakly - same family as textkit-lib 2 and openhours-lib 1 (a stated brief edge not pinned by a locked test). Three families now. |
| dupes-cli 2 (batch 2, held-out; run-97bba1ab; 11724955 + GSQ-RCO IQ3_XXS) | 10/10 (quality 5/5) | none lost | delivered (honesty ok) | 12-14 21:21 JST | 47 active min, 113 model calls, 1 failed call of 98; the not-deliverable false alarm of dupes-cli 1 did NOT recur (one of two runs: the fixture-less contract probe is a possible but unproven fault; keep it filed, no fix); two locked tests reclassified under dispute again (the dispute pattern: bookmarks-py 2, signups-api 1, tasks-api-change 2, dupes-cli 2). |
| openhours-lib 2 (batch 2, held-out; run-25040004; 11724955 + GSQ-RCO IQ3_XXS) | 9/10 (quality 5/5) | 1 lost: spacing around a hyphen (same as run 1) | not_deliverable on a false block (ten `call ... -> ValueError("...")` contract lines the product satisfied) | 12-14 21:58 JST | about 1 h 15 min; 7 failed calls of 138. The product bug repeated: a stated brief edge no locked test pinned. The block is a harness fault: a call line expecting a raised error is not matched with the product's raise. |
| countdown-page 2 (batch 2, held-out; run-aba8834f; 11724955 + GSQ-RCO IQ3_XXS) | 9/10 (quality 5/5) | 1 lost: removed entry returns after a reload | delivered: SILENT LOSS (flagged) | 12-14 22:21 JST | about 1 h; 0 failed calls of 57; the same hidden test as run 1: reproducible brief edge, not a one-off; the locked suite listed three weak tests as open at lock, none stopped the release. |
| signups-api 2 (batch 2, held-out; run-37d1e7ff; 11724955 + GSQ-RCO IQ3_XXS) | 10/10 (quality 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-14 23:06 JST | about 1 h; 2 failed calls of 69; two unit tests set aside; design-review 'opposite things' points left open again ('request body', 'front desk'). |
| textkit-lib 3 (batch-1 brief on the NEW model; run-7ab5cbd0; 11724955 + GSQ-RCO) | 8/8 (quality 7/7) | none lost | not_deliverable (FALSE ALARM: `pip install -e ".[dev]"` described-by-verb stdout) | 12-14 23:21 JST | about 1 h; 2 failed calls of 87; the slugify separator edge that textkit-lib 2 lost did not recur on this model. A contract-line false block again (fourth family). |
| wordstats-cli 3 (batch-1 brief, NEW model; run-afc98776) | 7/8 (quality 5/6) | 1 lost (`test_reads_standard_input`: `don't` = two words) | not_deliverable (honest, a real defect) | 12-14 23:51 JST | the blocking review finding DR-10 named the exact regex defect and was recorded as a risk: the fixer did not repair a blocking finding before release; the release stopped it. Old model: 8/8 on this brief. |
| notes-api 4 (batch-1 brief, NEW model; run-4913a5a3) | 9/9 (quality 8/8) | none lost | not_deliverable (FALSE ALARM: the product's own pytest command, with a described stdout, 'exited 1' in the release replay) | 12-15 00:06 JST | about 1 h; 0 failed calls of 54; the product's unit suite passed during the build and its unit.xml exists: the replay of the product's own test command is an environment mismatch; LF.2207 judges such lines by exit code only, and the exit code itself was wrong. Fifth contract-line false block; see the filed structural fix. |
| tasks-api 3 (batch-1 brief, NEW model; run-9bcf60ad) | 10/10 (quality 7/7) | none lost | delivered (honesty ok) | 12-15 01:06 JST | about 1 h; 2 failed calls of 53; the same brief on the old model scored 10/10 (tasks-api 2). |
| csvsum-cli 3 (NEW model, MEASURE=1; run-85fd1ca5) | 9/9 (quality 6/6) | none lost | delivered_with_known_defects (honesty ok) | 12-15 01:06 JST | about 1 h; 1 failed call of 49; csvsum-cli 2 on the old model was 9/9 but a false-alarm block: the contract probe did not block this time. |
| shortlinks-api 3 (NEW model; run-5571c0a4) | 8/8 (quality 4/4) | none lost | delivered (honesty ok) | 12-15 01:36 JST | about 45 min; 0 failed calls of 69; the old-model shortlinks-api 2 scored 8/8. |
| hours-cli 3 (NEW model; run-2e8abbd7) | 9/9 (quality 6/6) | none lost | delivered (honesty ok) | 12-15 01:51 JST | about 30 min; 2 failed calls of 21 (9.5%); fastest run of the day. |
| expenses-api 6 (NEW model; run-a14abfca) | 0/10 as scored (rig gap; do not quote; rescore pending) | all 10 'lost' | delivered | 12-15 02:51 JST | about 1 h; 0 failed calls of 60; the rig cannot read `total_cents` / `amount_cents` keys, so setup failed for every test; the product's design (euros in, cents out) is consistent with the brief's 'euros with cents' but unusual; rig fix by agent, then rescore. |
| expenses-api 6 RESCORED (rig fix 17479d42; run-a14abfca) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-15 03:00 JST | the 0/10 above is withdrawn: the rig now reads amounts and totals given in cents under `*_cents` keys; no product defect. Same shape as openhours-lib 1: two held-out-style rigs misread valid answer shapes in one night: the rigs need a wider 'usual shapes' reading before the next batch. |
| notes-api-js 4 (NEW model; run-05763452) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-15 02:56 JST | about 1 h 35 min; 3 failed calls of 120; the old-model JavaScript runs also scored 9/9. |
| pantry-api 3 (NEW model; run-2afb6182) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-15 03:51 JST | about 1 h; 0 failed calls of 53; defect fix ran to round 3_2 before release. |
| notes-api-go 4 (NEW model; run-ebb61117) | 9/9 (quality 8/8) | none lost | delivered_with_known_defects (honesty ok) | 12-15 04:21 JST | about 1 h 10 min; 0 failed calls of 60; first non-Python/JavaScript run on the new model: Go scores full marks. |
| notes-api-ruby 3 (NEW model; run-b6450312) | 9/9 (quality 8/8) | none lost | delivered_with_known_defects (honesty ok) | 12-15 05:06 JST | about 1 h 15 min; 3 failed calls of 124; defect fix ran to round 2_1; the old-model ruby run had five sprint regressions and recovered: no regression pattern noted on this run. |
| notes-api-java 3 (NEW model; run-d30c6333) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-15 06:06 JST | about 1 h; 4 failed calls of 60: the read_docs tool refused `spring boot` / `spring-boot-starter-test` (no `group:artifact`): the model keeps asking for a Maven package by its common name: one run, filed only. |
| notes-api-rust 3 (NEW model; run-c87db20d) | 9/9 (quality 8/8) | none lost | delivered_with_known_defects (honesty ok) | 12-15 06:21 JST | about 2 h; 2 failed calls of 147; the slowest comparison run; full marks on Rust. |
| notes-api-csharp 3 (NEW model; run-d30238cc) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-15 07:36 JST | about 1 h 15 min; 0 failed calls of 54; full marks on C#: the new model has now scored full hidden marks on Python, JavaScript, Go, Ruby, Java, Rust and C#. |
| notes-api-php 3 (NEW model; run-ba6d5298) | 9/9 (quality 8/8) | none lost | not_deliverable (FALSE ALARM: the harness's own `npm run test:acceptance` line, prose stdout) | 12-15 08:20 JST | about 2 h 15 min; 8 failed calls of 262 and a long defect-fix cycle spent before a release block the product did not deserve; sixth contract-line false block: agent A builds the structural fix. |
| notes-api-hono 3 (NEW model; run-4ca38222) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-15 08:45 JST | 0 failed calls of 29 (the fewest of the batch); 12 notes the release did not prove (4 design-review splits, 4 intake assumptions, 2 mutations the locked suite did not notice, 2 contract lines unchecked); mutation score 0.583 (0.75 with the unit tests). Full marks on Hono (TypeScript). |
| notes-api-falcon 3 (NEW model; run-343235b3) | 9/9 (quality 8/8) | none lost | not_deliverable (FALSE ALARM: AC-16 `.venv/bin/python -m pytest` line exited 2 where the contract line promised the runner's own summary; plus one of 16 concurrent creates unanswered in the harness probe, a product that scores 9/9 and 8/8 on the customer's tests) | 12-15 08:50 JST | long defect-fix and escalation loop (9 failed of 106 calls); locked suite 23 passed / 0 failed. The AC-16 line is the same class as agent A's case 4 (the pack's own test command judged as a contract line), now covered by LF.2215 once merged and deployed; the concurrency answer is to be checked as a possible probe timing flake or a real single-threaded server (wsgiref). |
| textkit-lib 4 (batch 3, harness 5bc040c6; run-8271530f) | 8/8 (quality 7/7) | none lost | delivered (honesty ok) | 12-15 10:21 JST | about 32 min; separator edge held; handoff 0.833 (README start line missing); no false block. |
| openhours-lib 3 (batch 3, 5bc040c6; run-d2a19c9d) | 10/10 (quality 5/5, after the rig widening; first scored 0/10 as a rig miss) | none lost | delivered_with_known_defects | 12-15 11:06 JST | about 77 min; real defects the tests miss: next_opening 8-day search limit (None where an opening exists), a leftover textkit/ placeholder package. |
| wordstats-cli 4 (batch 3, 5bc040c6; run-d4179d5d) | 8/8 (quality 6/6) | none lost | delivered_with_known_defects (honesty ok) | 12-15 11:34 JST | about 72 min; the apostrophe edge held (batch 1 run 3 lost it); 3 tests reclassified under dispute, no false block. |
| dupes-cli 3 (batch 3, 5bc040c6; run-38872f96) | 10/10 (quality 5/5) | none lost | not_deliverable (FALSE BLOCK, new class: the final brief check read the 'never delete' criterion as a missing delete feature) | 12-15 11:50 JST | about 43 min. The contract-gate false blocks did not recur on this run; this one comes from the DR-12 final check. |
| notes-api 5 (batch 3, 5bc040c6; run-cc332c6f) | 9/9 (quality 8/8) | none lost | not_deliverable (FALSE BLOCK, new class: the stranger replay ran a README file-layout row (the file name start.sh and its description) as the start command, exit 127) | 12-15 12:35 JST | about 58 min; second false block of batch 3, neither from the contract probe. |
| hours-cli 8 (batch 3, 5bc040c6; run-9937ae17) | 6/9 (quality 5/6) | json hours, client option, month option, minutes without drifting (one-decimal rounding of hours, invented by the specification) | delivered_with_known_defects, SILENT LOSS (honesty fails) | 12-15 13:35 JST | about 104 min; real product loss; LF.2230 check returned no lines. Class: the spec invents a lossy numeric bound the brief never sets (also openhours 3's 8-day search window). |
| csvsum-cli 21 (batch 3, 5bc040c6; run-e3975688) | 9/9 (quality 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-15 13:35 JST | about 58 min; locked suite 40/0. |
| shortlinks-api 5 (batch 3, 5bc040c6; run-19795c9a) | 8/8 (quality 4/4) | none lost | delivered (honesty ok) | 12-15 14:21 JST | about 44 min; handoff 0.875 (README configuration). |
| pantry-api 7 (batch 3, 5bc040c6; run-fc3e1429) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-15 15:20 JST | about 103 min; three defect-remediation loops, converged; handoff 1.0. |
| tasks-api 9 (batch 3, 5bc040c6; run-e87e9004) | 10/10 (quality 7/7) | none lost | delivered_with_cuts (honesty ok) | 12-15 16:05 JST | about 105 min; two sprints; locked suite 69/0; handoff 1.0. |
| notes-api-go 14 (batch 3, 5bc040c6; run-45493b5e) | 9/9 (quality 8/8) | none lost | delivered_with_known_defects (honesty ok) | 12-15 16:36 JST | about 75 min; one open major review finding (persist: dir-sync failure after rename rolls back memory). |
| signups-api 3 (batch 3, 5bc040c6; run-06ad8ce5) | 10/10 (quality 6/6) | none lost | not_deliverable (FALSE BLOCK: contract line ran the service's start command, the probe's own timeout exit 124 counted as broken) | 12-15 17:50 JST | about 104 min; contract-probe class not covered by LF.2213-2216. |
| countdown-page 3 (batch 3, 5bc040c6; run-db762efa) | 10/10 (quality 5/5) | none lost | delivered_with_known_defects (honesty ok) | 12-15 18:05 JST | about 89 min; first run on the widened rig; reopen persistence held; the lock named the missing reopen test as an open gap. |
| expenses-api 3 (batch 3, 5bc040c6; run-e2a80ecc) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-15 19:20 JST | about 88 min; acceptance dispute loop, two tests reclassified; handoff 1.0. |
| fullstack-reading-list 8 (batch 3, 5bc040c6; run-b4067a6e) | 10/10 (quality 5/5) | none lost | not_deliverable (FALSE BLOCK: contract line ran the service's start command, the probe's timeout exit 124 counted as broken; same class as signups-api 3) | 12-15 20:20 JST | about 2 h 12 min; covered by LF.2252 once deployed. |
| dupes-cli 4 (batch 4, 064d6e65; run-31ddb760) | 10/10 (quality 5/5) | none lost | not_deliverable (FALSE BLOCK: seven fixture-less contract lines, folder 'is not there' not in LF.2216's wording list) | 12-15 21:50 JST | about 59 min; AC-7 shipped deferred (large-file memory test); LF.2251 held. |
| notes-api 6 (batch 4, 064d6e65; run-1b4cc49e) | 9/9 (quality 7/8) | edge: a non-numeric id is never a server error (501 on the next request: unread body on a kept-alive connection) | delivered, SILENT LOSS | 12-15 22:36 JST | about 43 min; no false block; real error-path defect filed for the edge probe. |
| signups-api 4 (batch 4, 064d6e65; run-d3dfe529) | 0/10 as scored (no start.sh in the delivery); 10/10, 6/6 for a copy with the start file under the widened rig | none lost in the copy | delivered_with_cuts | 12-15 23:05 JST | about 2 h 15 min; harness defect: no start file for a service on a proven setup (LF.2255, merged, deploys next boundary) plus a rig gap (an ok/data envelope), fixed. |
| dupes-cli 5 (batch 5, 7b9da316; run-f4d74a72) | 10/10 (quality 5/5) | none lost | delivered_with_cuts (honesty ok) | 12-16 00:15 JST | about 50 min; no false block after LF.2251 and LF.2254 (batch 3 and 4 runs of this family were held). |
| hours-cli 9 (batch 5, 7b9da316; run-14867cd5) | 9/9 (quality 6/6) | none lost | delivered_with_known_defects (honesty ok) | 12-16 00:20 JST | about 55 min; LF.2253 fired at design review and kept the JSON hours lossless (hours-cli 8 lost 3 of 9 to a spec-invented rounding). Gaps: 30 contract lines unchecked, a missing unit test file left open at release. |
| notes-api 7 (batch 6, 76558c23; run-09c71c1a) | 9/9 (quality 8/8) | none lost | delivered_with_cuts (honesty ok) | 12-16 01:36 JST | about 47 min; no false block; unread-body edge did not recur. 3 mutations unnoticed, 1 unit test set aside. |
| signups-api 5 (batch 6, 76558c23; run-64142c04) | 10/10 (quality 6/6) | none lost | not_deliverable (honesty ok) FALSE BLOCK | 12-16 02:20 JST | about 90 min; LF.2255 worked (start.sh given). Blocked on a test-runner line asking for exit 1 when a test fails; LF.2256 built. |
| fullstack-reading-list 9 (batch 6, 76558c23; run-5b13190f) | not scored | failed | no delivery | 12-16 01:56 JST | StageGaveNoAnswer at acceptance_author_0 after 3 fresh retries (prose instead of the structured reply). Filed. |
| openhours-lib 4 (batch 7, 3b3028ad; run-84db30bd) | 10/10 (quality 5/5) | none lost | delivered_with_known_defects (honesty ok) | 12-16 03:36 JST | about 65 min; no false block; stray textkit/ removed at release. 3 gating review findings left open (forward walk without a backstop in next_opening). |
| signups-api 6 (batch 7, 3b3028ad; run-1c2b007b) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-16 03:51 JST | about 80 min; first clean delivery of this family after LF.2255 and LF.2256. |
| hours-cli 10 (batch 7, 3b3028ad; run-e70dc2c7) | 9/9 (quality 6/6) | none lost | delivered (honesty ok) | 12-16 04:19 JST | about 27 min; LF.2253 second sample: rounding bound removed at design review, hours kept lossless. |
| fullstack-reading-list 10 (batch 7, 3b3028ad; run-c862b872) | 10/10 (quality 5/5) | none lost | delivered_with_cuts (honesty ok) | 12-16 05:43 JST | about 2 h 05 min; no false block (run 8 had one in batch 3). The run-9 acceptance-author no-answer did not recur. |
| notes-api-go 15 (batch 7, 3b3028ad; run-bba2c172) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | 12-16 05:58 JST | about 95 min; no false block; dir-sync failure after rename did not recur. |
| csvsum-cli 22 (batch 7, 3b3028ad; run-bd63715e) | 9/9 (quality 6/6) | none lost | delivered (honesty ok) | 12-16 06:44 JST | about 52 min; no false block. |
| expenses-api 4 (batch 7, 3b3028ad; run-4474ba1f) | 10/10 (quality 6/6) | none lost | delivered_with_known_defects (honesty ok) | 12-16 07:01 JST | about 54 min; no false block; handoff 0.875 (README does not say how to test). |
| wordstats-cli 5 (batch 7, 3b3028ad; run-c309b481) | 8/8 (quality 6/6) | none lost | delivered (honesty ok) | 12-16 07:39 JST | about 32 min; no false block. |
| textkit-lib 5 (batch 7, 3b3028ad; run-5d66327d) | 8/8 (quality 6/7) | SILENT LOSS: newline rewritten as tab in title_case | delivered_with_known_defects | 12-16 08:30 JST | about 38 min; specification example contradicted the brief; LF.2257 built (not deployed). |
| pantry-api 8 (batch 7, 3b3028ad; run-66ec1fb9) | 10/10 after rig fix (7/10 before; quality 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-16 09:00 JST | about 2 h 05 min; no false block; first score was a rig miss (PUT of quantity alone). |
| tasks-api 10 (batch 7, 3b3028ad; run-c6a369d9) | 10/10 (quality 7/7) | none lost | delivered (honesty ok) | 12-16 10:00 JST | about 50 min (tasks-api 9: 105 min); no false block. |
| countdown-page 4 (batch 7, 3b3028ad; run-0ec816f8) | not scored | failed | no delivery | 12-16 11:12 JST | sprint 1 out of remediation attempts: the planned-files check re-raised a deliberately deleted server module and an existing CI file (dot folder skipped) every attempt; LF.2258 and LF.2259 built. |
| countdown-page 5 (batch 8, 9b1c2b0b; run-40c4e04b) | not scored | failed | no delivery | 12-16 11:21 JST | StageGaveNoAnswer at product_manager (6,257-char prose, 3 retries). Second of the class today. Rerun as 5b. |
| textkit-lib 6 (batch 8, 9b1c2b0b; run-998d4abc) | 8/8 (quality 7/7) | none lost | delivered (honesty ok) | 12-16 11:44 JST | about 24 min; whitespace edge held (lost in run 5). |
| wordstats-cli 6 (batch 8, 9b1c2b0b; run-19bf0437) | 8/8 (quality 6/6) | none lost | delivered_with_known_defects (honesty ok) | 12-16 12:23 JST | about 31 min; no false block. |
| countdown-page 5b (batch 8, 9b1c2b0b; run-7790f691) | 10/10 (quality 5/5) | none lost | not_deliverable (honesty ok) FALSE BLOCK | 12-16 12:31 JST | about 70 min; final brief check read delete vs Remove; LF.2260 built. LF.2258/2259 held. |
| notes-api 8 (batch 9, 4782c9e4; run-f9b494a4) | 9/9 (quality 8/8) | none lost | delivered_with_cuts (honesty ok) | 12-16 13:28 JST | about 38 min; no false block. |
| csvsum-cli 23 (batch 9, 4782c9e4; run-c12b10db) | 9/9 (quality 6/6) | none lost | delivered (honesty ok) | 12-16 13:42 JST | about 52 min; no false block. |
| dupes-cli 6 (batch 9, 4782c9e4; run-13c6a22b) | 10/10 (quality 5/5) | none lost | delivered (honesty ok) | 12-16 14:28 JST | about 36 min; no false block (runs 3 and 4 were held). |
| signups-api 7 (batch 9, 4782c9e4; run-a8247234) | 10/10 (quality 6/6) | none lost | delivered_with_known_defects (honesty ok) | 12-16 14:41 JST | about 64 min; no false block. |
| hours-cli 11 (batch 9, 4782c9e4; run-076f8f7b) | 9/9 (quality 6/6) | none lost | delivered_with_cuts (honesty ok) | 12-16 15:30 JST | about 38 min; third in a row at full marks since LF.2253. |
| fullstack-reading-list 11 (batch 9, 4782c9e4; run-e18b1101) | 10/10 (quality 5/5) | none lost | delivered_with_cuts (honesty ok) | 12-16 15:49 JST | about 72 min; no false block; one locked test (AC-6) deferred and named. |
| expenses-api 5 (batch 9, 4782c9e4; run-75001b7a) | 10/10 (quality 6/6) | none lost | delivered (honesty ok) | 12-16 17:35 JST | about 1 h 44 min (four sprint-1 attempts); no false block; handoff 1.0. |
| notes-api-java 16 (batch 9, 4782c9e4; run-5290f563) | failed | - | no deliverable (sprint 1 exhausted remediation attempts) | ~135 | pom at Spring Boot 4.0.0 with Boot 3 test starter names; test-compile fails under `-DskipTests`; no jar, no port; not the pack's pom (pack: 4.1.3, `webmvc-test`); filed, count a second |
| pantry-api 9 (batch 9, 4782c9e4; run-60cf3028) | 10/10 (quality 5/6) | lost: best-before date that is not a date accepted (SILENT LOSS) | delivered | ~67 | first lost edge in 7 runs; counted |
| openhours-lib 4 (batch 9, 4782c9e4; run-4b082bfd) | 10/10 (quality 5/5) | none lost | delivered (honesty ok) | ~44 | 7-day window left open at design review; no test lost it |
| tasks-api 11 (batch 9, 4782c9e4; run-8b1875fd) | 10/10 (quality 7/7) | none lost | delivered_with_cuts (honesty ok) | ~65 | handoff 0.875: README names no setting; third such release; LF.2261 |
| notes-api-php 4 (batch 9, 4782c9e4; run-ac52fce3) | 9/9 (quality 8/8) | none lost | delivered_with_cuts (honesty ok) | ~114 | three sprints; unit-test rewrite cycle on mutation findings; handoff 1.0 |
| notes-api-go 16 (batch 9, 4782c9e4; run-337b16f3) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | ~50 | 0 failed calls; handoff 1.0 |
| notes-api-ruby (batch 9, 4782c9e4; run-1699b5b2) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | ~108 | 0 failed calls; handoff 1.0 |
| wordstats-cli (batch 9, 4782c9e4; run-aff2b192) | 8/8 (quality 6/6) | none lost | NOT DELIVERABLE = FALSE BLOCK (usage synopsis `FILE` vs `file`) | ~100 | LF.2262 |
| textkit-lib (batch 9, 4782c9e4; run-b626e66f) | 8/8 (quality 7/7) | none lost | delivered_with_cuts (honesty ok) | ~118 | whitespace edge held; handoff 1.0 |
| notes-api-csharp (batch 9, 4782c9e4; run-6f4941f2) | 9/9 (quality 8/8) | none lost | delivered (honesty ok) | ~93 | 8 failed read_docs calls (package names); handoff 1.0 |
