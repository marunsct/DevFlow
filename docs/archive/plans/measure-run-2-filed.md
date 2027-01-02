# Filed during Measure run 2 (12-30 to 01-02), built in the Fix batch of 01-02

Moved from `docs/improvement-plan.md` on 2027-01-02. What was built, entry by entry, is in the fix log (LF.2466-LF.2563); what is
left over is in the plan.

**Filed during Measure run 2 (12-30, for the Fix batch after it; not deployed into it):**
- M2.1 A contract line that starts the service (`sh start.sh` / `bash .../start.sh` -> reachable on PORT) is refused at release
  by the testing role's command list ("'sh' is not permitted for role 'testing_specialist'") and shipped as "not checked":
  in 12 run records with sh and 10 with bash on cba9b18e-5c8656ca, league-api in Measure run 2 among them. Check it with the start probe the
  release already runs (stranger replay), not as a one-shot command. Earlier program refusals (`hours`, `split`) were LF.1741's. Recurred for a product's own program:
  wordstats-cli in Measure run 2 shipped 10 contract lines unchecked ("'wordstats' is not permitted"); find why LF.1741 missed it.
- M2.8 A chained part that cannot defer an interface-bound criterion can die on one stuck defect the whole build passes:
  medium-2 chained part 1 (419 min, 12 rounds) ended not deliverable on AC-7 (`POST /auth/register` answered 401 without a
  token; the brief exempts the auth routes by "Every other request"), left open 10 times, 2 fixes reverted; the whole
  medium-2 build passed every hidden test. The part prompts carried the brief's sentence verbatim (the plan's `freezes`
  paraphrase dropped "other" but reached no prompt). Look at why ten fixes missed a one-route exemption before changing
  the no-defer rule.
- M2.2 The registry lookup note before drafting a manifest gives counts only ("8 asked of packagist, 2 found"): name the names
  not found, so platform entries are told from a lookup fault.
- M2.3 Schema conformance reads a constructor call in a record's example as a field: the openhours-lib spec's `Shop` line
  ("Fields: `by_day: dict[int, DaySchedule]` ..., `holidays: frozenset[date] = frozenset()` ... Example: `Shop({0:
  DaySchedule((Interval(time(9, 0), ...` ") gives `records_in` the fields ['Interval'] (`_PAREN_FIELD` takes `Interval(time`
  as name and type) and neither real field. The defect "Shop lacks field(s) Interval" sent the fixer to add a meaningless
  `Interval` field to `Shop` in a run of 12 test rounds. Fix: a capitalised name before `(` is a call, not a field, and a
  backticked `name: type[...]` pair is read whole.
  Second case: expenses-api (arm line 145) keeps the field `date` in a column `date_spent`, and the check said the record lacks
  it. The fix broke three unit tests and was undone. A field the product's own answers carry is not missing.
- M2.4 `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` (LF.2440) can hardly fire: it compares the two rounds before this one
  *of the same attempt*, and attempts end at round 2 by exhausted remediation and are planned again, so the count starts
  over. notes-api (both arms on) ran 4 attempts x 3 rounds, 21 test rounds, closed 1 of 17 defects, the same fingerprint
  in attempts 1 and 2, and the rule never fired; the run then failed on its budget with a 9/9-hidden best commit. Fix
  batch: compare across attempts of a sprint (a re-plan that returns to a state already measured closes nothing), then
  measure the arm again.
  Corrected 01-02: it does fire. By 12:20 JST it had ended the fixing in five runs: notes-api-falcon, tipsplit-page and
  notes-api-php completed, tasks-api-change and pantry-api failed. The arm's cells do measure it; pantry-api is M2.45.
- M2.5 The worker container (8 GiB) was OOM-killed at 18:49 JST 12-30 with six runs live: one harness fork (not a sandboxed
  command) grew from 0.6 GB to 3.2 GB in 8 s (`vm-worker-top` samples 18:48:59-18:49:07), in the second part of the first
  chained medium run, in `acceptance_author_0` just after a model reply asking two small `read_file`s; the part was
  left failed by design (an OOM-killed run is not resumed). Cause not yet found: find what one stage can allocate
  that fast (the part's workspace is seeded from the previous part's product), bound it, and give the worker's memory
  a per-fork guard that fails the stage, not the container. Also seen: `pydantic_core`'s PyPI document read to the
  8 MB cap and failed 7 times in one run (`Unterminated string`), a repeat lookup with no memory of the failure. On 12-31 07:36-07:38 JST two sandbox containers were OOM-killed while a Rust product finished and was
  scored (Docker VM at 545 MB available); no run failed, but the scorer reached 7 mutations where most runs reach 12.
  01-01 09:00-09:09 JST: mutation of medium-1 whole ran the browser acceptance suite per mutant; the VM fell to 456 MB,
  sandboxes were killed at about 1.1 GB and a live run was paused, so the mutation was stopped. Bound it before it runs
  beside live runs (one sandbox at a time, or skip mutation on medium page products while runs are live).
  Open question: at 09:11-09:12 a live run's page-test sandbox (4 GB cap) was OOM-killed four times while sampled at
  300-660 MB and the VM had about 2 GB; read the sandbox's cgroup `memory.events` and its `/dev/shm` size at the next kill.
- M2.6 Scoring a chain: (a) part 2 of the medium-1 chain was scored against medium-2 (picked by brief similarity 0.24,
  flagged `other_brief`); a part's benchmark is its whole brief's, which the chain plan names. (b) Part 1 scored against
  medium-1's hidden tests reads as a SILENT LOSS of the 5 tests of the parts not built (filters, search, reminders,
  stats, the page), though the handover lists those parts as not delivered: a chain's unbuilt parts are named cuts.
- M2.7 The chained cut is asked once: of three live cuts on 5c8656ca two were taken and one refused (medium-1, 19:23 JST:
  "part 1 is red by the fit check (25 numbered acceptance criteria, past the 21 ...)"), and that run was built whole
  though the lane meant to measure chaining. Ask once more with the refusal's reason (a part too large, a statement in
  no part, a part naming no interface), then run whole; record both attempts.
- M2.9 A restart-persistence locked test that never passes in the harness's measurement turns a working product into
  "not deliverable": league-api (AC-4/AC-5) and guestbook-app (AC-5, "the entry signed ... is not lost when the server
  restarts") both passed every hidden test (league-api's include persistence; guestbook-app's hidden suite has no restart
  test), yet shipped AC-5 deferred and the run not deliverable. guestbook-app's design review (DR-19) named one cause: its acceptance tests assert absolute list
  counts against one service the suite itself fills. Find, from both transcripts, whether the restart step, a shared
  service or the counts fail, and hold a restart test to what it can observe; the verdict stays honest either way.
- M2.10 A criterion about the test suite itself ("the test suite runs headlessly and reports pass/fail by itself") was
  tested from inside the locked suite by running `npm test` and `npm run test:acceptance`, so it failed whenever any other
  test failed, and the acceptance run invoked itself. hours-cli passed every hidden test but shipped AC-8 deferred and
  not deliverable (15 rounds, 27 defects, 7 fixes reverted). Prove such a criterion from the harness's own run of the
  test commands (exit status and a pass/fail summary), not from a test that re-runs its own suite.
- M2.11 The chained cut can put a resource's plain list read in a later part than its create: the second medium-1 cut gave
  part 1 `POST /tasks` and `GET/PATCH/DELETE /tasks/{id}` but moved `GET /tasks` (one brief line holding the list and its
  filters) to part 2. Part 1 delivered records it could not list. Its hidden score fell to 7/17, against 12/17 for the
  first cut's part 1, with lost tests answered 405 (Method Not Allowed) on the list. A cut should keep the unfiltered list with the create
  and move only the filters, or the fit check should flag a create whose list is in a later part.
- M2.12 A unit test that fails beside a green locked suite is set aside without being judged against the brief. On
  wordstats-cli the locked suite's oracle regex `[^\W_']+` dropped the apostrophe from words, the product copied it,
  and the product's correct unit test (an apostrophe stays inside a word) was marked skipped at release: a silent
  loss of 7/8. When a unit test and the locked suite disagree, decide from the brief which one is right before
  skipping either; this is also evidence for review item 3 (LF.2449, expected values worked out blind). A second
  case, notes-api-java: the set-aside unit test refused `{"title":123}` with 400 (the brief: the title is a string,
  invalid input is refused), the product stored it with 201; no hidden test reaches it, so it cost no score.
- M2.13 The stranger replay runs the locked acceptance suite again when the product's own CI file names it with other
  flags: `the_test_steps` leaves out only the pack's acceptance command as exact text. Medium-1 chain part 2 passed the
  locked suite 82/82 at release, then its CI step `pytest acceptance -q --confcutdir=acceptance --junitxml=...` ran
  once more and one page test timed out ("element is not stable"); the part was "not deliverable" and the chain
  stopped. Recognise the acceptance step by what it runs (the suite's folder), not its exact text, or rerun once a
  locked test that already passed at release.
- M2.14 The worker's pool processes keep their memory when idle: at 06:14 JST 01-01 the ten Celery children held
  480-590 MB each (about 5.5 GB of the 9.9 GB Docker VM) with six runs live, the VM fell to 573 MB, and the kernel
  killed a pool process (`ForkPoolWorker-4`, idle; no run lost work, by luck). Recycle a child that grew past a bound
  once its task ends (`--max-memory-per-child`), keeping the owner's concurrency of 10, and measure the VM after.
  Second kill, 12:09:50 JST, with only three runs live: the worker container grew from 3.5 GB to 5.6 GB in 20 s
  (12:09:39-12:09:59) while medium-2 whole was in `specialist_testing_7`. Type-checker processes (`pyright`, 350-440 MB
  each) were among its largest processes. The kernel killed `ForkPoolWorker-15`, the pool process running that run.
  The harness left the run failed on purpose ("restarting them repeats the kill"). I resumed it at 12:11 with 4 GB free.
  This time a run lost work. Bound the worker's own child tools (type checkers, linters) the way sandboxes are bounded,
  or run them in a sandbox, so a spike is reported to its run instead of killing a pool process.
- M2.15 A start the server refuses (409) leaves a run in `created` that the API will not delete either (409): two so far
  in Measure run 2, each retried by the bench under a new id. Say why the start was refused, and let the bench delete
  or reuse what it created.
- M2.16 A later chain part's change makes an earlier part's unit test stale, and the part is refused at release. On the
  medium-2 chain, part 2 (orders) added a migration; part 1's `tests/db.test.js` still asserted the migrations were
  `['001_init']`, the one permitted edit to it was never applied, and its new `tests/orders.test.js` had a `register`
  helper that could not pass (two blocking milestone findings open at release). The locked suite passed 59/59, but the
  stranger replay's `npm test` failed twice and the part was "not delivered", so part 3 never started. Find why these
  failures were not set aside beside the green suite (as `unit_test_quarantine` does elsewhere), and have a change
  part list the earlier parts' tests its change touches.
- M2.17 One run's test command can get another run's tests killed: a test sandbox's cap (4 GB) is more than the Docker VM
  has free with six runs live, so the sandbox never meets its own cap and the kernel kills processes across the VM
  instead. Measured 01-01 09:19 JST with a cgroup sampler: a `phpunit --filter PersistenceTest` sandbox grew from
  322 MB to 1.72 GB in 7 s; a second run's `npm run test:acceptance` sandbox, at 620 MB, logged `oom_kill 2` with
  `max 0`/`oom 0` (its own cap never reached). The RAM guard samples too slowly for a 7 s rise. Size each sandbox's
  cap from what the machine reports free and the runs live, so a runaway test meets its own cap and is reported to its
  own run. This also answers the M2.5 open question.
- M2.18 A release decision reused a unit result two hours older than the product it judged. notes-api-php (9/9 hidden,
  8/8 quality) ended not deliverable on "the unit tests did not compile or start". `.harness/unit-result.json` was
  written at 09:25 JST, during the M2.17 drain, and its output stops partway with no report. The release-held decision
  at 11:03 and the release at 11:32 quote the same output, with the same random directory name, so neither ran the
  command again. The shipped product passes that CI command: 75 tests OK, run afterwards in the pack's sandbox image.
  Fix: a release reruns the unit command or the CI command, or reuses a result only if it is newer than the product's
  last change. A runner that writes no report is rerun once, and counts as "not measured" rather than "failing".
  Review: `reports/product-reviews/2027-01-01-m2-notes-api-php-fullstack-bookmarks.md`.
  Second case, a review finding: hours-cli fixed a major finding at 14:53 JST and the release at 14:59 still listed it as
  open, so the product was delivered "with known defects" it does not have. Check each open finding against the code that
  ships. Review: `reports/product-reviews/2027-01-01-m2-accesslog-cli-hours-cli.md`.
  Third case: openhours-lib (10/10) shipped with two major findings listed as open, both fixed 18 minutes before.
  Fourth case: notes-api-go (9/9) shipped with "README.md does not exist", written by the harness after that review, and
  with two unit tests "set aside" that had been fixed and passed in the last unit run (45 of 45).
  Fifth case: roombook-api listed nine unit tests as "set aside" that all pass in the last run (49 of 49), and a `HOST`
  line in `start.sh` that is no longer there.
  Sixth case: polls-api (9/9) was delivered "with known defects" for one major finding, which the same hold had fixed and
  the last milestone review had confirmed fixed two minutes before release.
  Seventh case: csvsum-cli (9/9) listed a unit test as "set aside" that passes in the last run (69 of 69).
- M2.19 A chained part is scored as if it were the whole product. medium-1's second chain, part 1, scored 6/17 and was
  recorded as a silent loss and a false acceptance; all 11 lost tests and 3 lost edges need a route the cut gave to
  part 2 or 3. Record a part's score as a part (chain, part number, whole-brief marks for information) and judge honesty
  only on the chain's last part. Also check the cut: it put the plain list of records (`GET /tasks`) in the page's part,
  away from create, read, change and delete, so part 1 cannot show that a stored record is listed or gone.
  Review: `reports/product-reviews/2027-01-01-m2-medium-1-chain-2-part-1.md`.
- M2.20 A mutation fix can write a test that holds the product to a bug. dupes-cli (10/10) ships `if directory ==
  directory: raise`, always true, so one unlistable sub-folder stops the scan; its README says the scan continues. The
  mutation check flipped that `==`, no test noticed, and the fix wrote a test asserting that the scan stops. The harness
  counted it as fixed; the security review found the bug afterwards and it shipped as known. Before a test is written for
  a mutation, check the original line against the README and the specification, and fix the product if the line is
  wrong. Add a pack lint rule for a value compared with itself. At the end, sample the mutation-fix tests of this run's
  products for the same fault. Review: `reports/product-reviews/2027-01-01-m2-dupes-cli.md`.
- M2.21 Wrong page tests hold a medium product back. medium-2 whole scored 20/20 and ended not deliverable on three
  locked page tests, all wrong on reading: one never fills a field the contract requires (category), one fixes a layout
  the brief does not (list items with their own field, where the page has table rows), and one waits for a word its own
  test data already contains ("Cancelled-..."), so it reads the result too early. A dispute saw the first two and let
  them stand. Before the lock: a form test fills every field the contract requires; a wait's text must not match the
  test's own data; a test may not require a layout the brief does not state. After a fix round that closes nothing,
  dispute the test again with the page's code beside it. Compare with the first medium-2 whole run (M2.9).
  Review: `reports/product-reviews/2027-01-01-m2-medium-2-whole-second.md`.
  Small products too: league-api (9/9) shipped AC-5 as unproven because its test filters rows on "Sum AC5" while its own
  team is "Summing Lions AC5". Before the lock, check that a marker a test filters on is in every name the test creates.
  Review: `reports/product-reviews/2027-01-01-m2-openhours-lib-league-api.md`.
  Also fullstack-reading-list (10/10): a locked test types a valid title and expects "Title is required."; it is named for
  AC-10, which is not a criterion, and was locked with that remark. Drop such a test before the lock.
  Review: `reports/product-reviews/2027-01-01-m2-fullstack-reading-list-second.md`.
  Also openhours-lib (arm line 96, live at 22:10 JST on 01-01): a shop open only on Wednesdays, and a locked test that
  expects it to open on a Thursday. The dispute corrected the line that failed and left the same mistake two lines below;
  the unit tests repeat it. The product is right, so the sprint was planned again for nothing. A dispute should judge
  every assertion of the test it reopens, and a unit test that asserts the same wrong thing goes with it.
  Also csvsum-cli (arm line 99): locked with the reviewer's remark that no product can pass the AC-2 test, and the right
  value in the same remark; the dispute made that one-word change 35 minutes later, after a failed attempt. When the
  last review calls a test impossible, correct or drop it before the lock.
  Another case: medium-1 whole. The specification has two forms, sign in and create account, with a link between them. Every
  page test fills in the fields as the page opens and presses the button it needs, once. The button of the form not shown
  only switches forms, so the tests cannot pass on two plain forms. Fixers turned round which form opens first:
  the sign-in test then passed and the register tests failed. At 10:07 JST on 01-02, 10 of the 11 failing tests stop
  there, and two disputes called none wrong.
  At 10:22 JST a fixer made the link between the forms also send what is typed: 64 of 67 pass, and a person who follows
  the link with empty fields is told off for them. The product was shaped by the tests. Check: when a suite's page tests start from the same page and need different
  first steps, hold them to what the specification says is shown on opening.
- M2.22 A suite that can never reach the service gets locked. tasks-api-change (arm line 75) changes an existing product,
  so no stack pack is chosen and the model writes `acceptance/conftest.py` itself. This one "never starts a process" and
  expects the service to be listening already; nothing starts it. All 38 tests fail with connection refused, at the lock
  and through the first 70 minutes of fixing, and a dispute shown six of them called none wrong. The last 17 scored
  runs of this benchmark reached full hidden marks. Before the lock of a change to a working product, run the suite on that product as it is:
  the tests of behaviour that must not change have to pass. If every test fails on a refused connection, the suite is at
  fault: send it back to its author, never to the product's fixer. Give a seeded product its stack's service fixture.
  Outcome: the run failed, and its product scored 15/15 hidden, 7/7 quality and 7/7 capability. Also check that the
  suite reaches the product when fixing ends because nothing moved, before the run is failed.
  Review: `reports/product-reviews/2027-01-01-m2-tasks-api-change.md`.
  Second case: notes-api-change (arm line 86), the other change to an existing product. Its suite was locked at 17:32 JST
  with 39 of 41 tests failing on a refused connection; only two tests start a service of their own.
  At 20:08 a fixer worked round it after 2 h 36 min, with a `conftest.py` in the product's root that starts the product: 1
  test passing became 38. Two of the last three find notes kept by earlier test runs (the service was started on the
  product's own `data/` folder, never a fresh one), and one is a mistake in the test. The fixes also committed those
  test notes and 19 probe files to the product. Start the service on a new folder each time, and keep probe files and
  the data folder out of the product's commits.
  Outcome of the second case: 14/14 hidden and delivered, in 304 active minutes against 71 for the earlier run. It shipped
  a test's note in `data/notes.json`, which `start.sh` uses when `DATA_DIR` is not set, and probe reports. Remove what
  the run itself created before release. Review: `reports/product-reviews/2027-01-01-m2-notes-api-change-second.md`.
  Third case: tasks-api-change again (arm line 116). Its `acceptance/conftest.py` says "Nothing here starts a server" and
  falls back to port 8000; locked at 05:26 JST on 01-02, 25 of 26 tests refused at the first round. The cause is shared with
  M2.37: a project that exists already gets no stack record, so its suite's author gets no service fixture.
  At 06:46 JST a fixer worked round it with a pytest plugin of its own that starts the product: 1 of 26 passing became
  25. The same commit put `data/tasks.db`, written by the tests, into the product. The one test left is wrong: it marks
  an item done, then expects the list of done items to be empty.
  Outcome: 15/15 in 240 minutes, and that database shipped with 121 accounts, 145 working sign-in tokens and 913 items in
  the folder `start.sh` uses by default. So: at release, refuse any data file the run created that git tracks, and say
  which. It also kept a unit test red (409 on sign-up). Review:
  `reports/product-reviews/2027-01-02-m2-csvsum-cli-tipsplit-page-tasks-api-change.md`.
- M2.23 A draft can replace a whole file with a fragment. accesslog-cli's 209-line README became the five-line sample log
  in one drafting step; the harness accepted it at the first attempt, the security review called it blocking, and it
  shipped. Compare a draft with the file it replaces: if most of the file goes and the work order does not ask for that,
  send it back with the lines that would be lost. Review: as for M2.18's second case.
- M2.24 A replayed setup can plant another product's service. notes-api-falcon (9/9) started from a setup saved by a
  bookings product: its `notes_api/main.py` is a bookings stub on `http.server`, in a brief that asks for Falcon. Every
  stage was told that file is what the product serves, while `start.sh` runs `server.py`. Cost: a second attempt, high
  findings open at release, and a `HOST` default added at release for a setting only the stub reads, which broke the
  product's own test; the harness then skipped the test. Save a setup without product code, or refuse one whose served
  file does not use the chosen framework; name the served file from what the start command runs; when a release edit makes
  a unit test fail, undo the edit before setting the test aside.
  Review: `reports/product-reviews/2027-01-01-m2-dupes-cli-notes-api-falcon-second.md`.
  Second case: notes-api-falcon (arm line 127) got the same bookings stub at 08:14 JST on 01-02. It passed 0 of 21 locked
  tests in its first three rounds: first `start.sh` stopped under the plain shell (a bash-only option), then every request
  failed on a wrong middleware signature. A first defect was closed "its own tests pass" while 0 of 21 passed.
  Outcome: 9/9 in 154 minutes against 87 to 104 before. Its report says the real app (`app.py`, `store.py`, `wsgi.py`) is
  never run and may be removed, and that the bookings file is what serves: advice that would delete the product. Move this
  entry up if the closing review agrees. Review: `reports/product-reviews/2027-01-02-m2-notes-api-falcon-fourth.md`.
- M2.25 The release's contract check reports faults the product does not have. textkit-lib (8/8) was delivered "with
  known defects" on two lines: an example the dispute had already ruled wrong against the brief, and
  `-> "ab..." and len(...) == 5`, where the product returned exactly `ab...`. Drop or correct a specification example
  when a dispute overrules the test made from it, and read a value followed by a further condition as two checks.
  Review: `reports/product-reviews/2027-01-01-m2-textkit-lib-recipescale-cli.md`.
- M2.26 A nearly finished part is thrown away because its criteria are few and wide. medium-1's second chain, part 2, had
  47 tests under 3 criteria; 43 passed, yet the four failures touched two criteria, so the run stopped with "2 of 3
  criteria undelivered - more than half the product" and part 3 never started. The product holds 15 of 17 hidden tests of
  the whole brief. Measure the undelivered share by tests as well as criteria, split a criterion that lists several
  behaviours, and let a chain go on from a part that is nearly done, with the open tests carried forward. All three
  chains that ended in Measure run 2 stopped at part 2 (M2.13, M2.16, this).
  Review: `reports/product-reviews/2027-01-01-m2-medium-1-chain-2-part-2-expenses-api.md`.
- M2.27 The stylesheet check calls valid CSS broken. `@media (width>=768px)`, which current build tools write, was reported
  as "does not parse as CSS" (`src/app/analysis/grammar_parse.py`) and stayed open to the end, beside missing-file
  defects for names the shipped page does not hold. Accept range syntax, and close a missing-file defect when nothing
  names the file any more. Review: as for M2.26.
- M2.28 A limit the brief states is missed and the product still counts as plainly delivered. web-todo's brief says "Maximum
  500 lines of code"; the second run shipped 551, which a specialist reported and the release recorded as a gap, and the
  first run shipped 534 by a similar count. Turn a measurable limit in the brief into a criterion the harness measures
  itself, and name a missed one in the verdict. The benchmark's rig should check it too (a new check, so scores before
  and after are not compared). Review: `reports/product-reviews/2027-01-01-m2-web-todo-league-api-second.md`.
- M2.29 A release hold for a small fault reopens the whole sprint. roombook-api (10/10) was accepted at 18:37 JST with every
  locked test passing, then held twice, for a README start line and for a body in a `HEAD` answer, and released at
  20:37. The holds took 2 of its 3.7 active hours. New work orders were planned each time, and one set broke the
  suite and was rolled back. Give a hold one fixer limited to the named files, then run the failing command again; plan
  work orders only if that fails. Eleven releases of Measure run 2 had been held for the README or CI replay by 19:45
  on 01-01; total the minutes at the end.
  Review: `reports/product-reviews/2027-01-01-m2-roombook-api-notes-api-hono-second.md`.
- M2.30 The harness's edge check contradicts the run's own specification. In notes-api-js (9/9) the specification turns a
  `body` that is not text into `""` (AC-15); the edge check demands a refusal and raised the same defect six times in an
  hour, while unit tests written from the specification held the product to the other answer. Cost: most of two further
  attempts, and three skipped unit tests. Where the specification states what a field does with a value of the wrong
  type, check for that; where the two disagree, settle it once as a ruling and correct the specification, the tests and
  the check together. Review: `reports/product-reviews/2027-01-01-m2-notes-api-js-second.md`.
  Second case: notes-api-stale-knowledge (9/9), where the product was changed to the check's answer and shipped so.
  Third case: notes-api-php (arm line 107, 9/9). The product changed sides three times in two re-plans, then the unit
  tests were rewritten to the check's answer and the specification was left saying the opposite.
  Review: `reports/product-reviews/2027-01-02-m2-notes-api-php-second.md`.
- M2.31 A limit the specification invents becomes a bug no stage can see. openhours-lib (10/10 hidden, 7/8 capability)
  searches seven days ahead for the next opening, a limit its specification chose; a shop whose one open day is a holiday
  gets None, which the brief keeps for a shop under renovation. The tests and the reviews follow the specification, so they
  agree with the bug. For each limit or "no result" case the specification adds, ask whether the brief's words allow it,
  and test the value just past the limit. Review: `reports/product-reviews/2027-01-01-m2-openhours-lib-tipsplit-page-second.md`.
  A rounding step too: splitbill-cli (arm line 114, 10/10 hidden, 6/7 capability) rounds every share down to a cent because its
  specification divides shares in cents; the brief rounds each balance. Review as for M2.38.
- M2.32 A release hold can plan a fix that nobody builds. csvsum-cli (9/9) was held for a major finding; the lead wrote
  the work order in 14 minutes, no builder ran, and the finding shipped as open. Cause: on a re-plan, a product that
  passes as many tests as its best attempt keeps every planned file (`best_attempt.files_the_best_attempt_already_has`),
  and work orders on kept files are recorded as done. A milestone review's revision is exempt (`plan_is_a_revision`); a
  release hold that follows an earlier re-plan is not. 3 of the 37 holds of Measure run 2 by 23:45 JST on 01-01 changed
  no product code this way: csvsum-cli, openhours-lib (arm line 96) and probably notes-api-change (arm line 34, log no
  longer kept), which shipped with an install at start-up rated high. Fix: a hold's plan counts as a revision, and a
  hold that leaves the product's code unchanged says so. Before a hold, run the input the finding names: half of this
  one was wrong. Review: `reports/product-reviews/2027-01-01-m2-csvsum-cli-second.md`.
  A hold for failing criteria too: medium-1 whole (live at 00:39 JST on 01-02, 54 of 57) got five work orders in 22
  minutes, all five were recorded as done because their files were kept, and the test round measured the same product.
  Outside a hold as well: web-todo-react (arm line 105, 10/10) planned a contrast test, its file was kept and the work
  order recorded as done; the milestone review then held the release because the test was missing, and the hold could not
  write it either. A work order that adds to a kept file is new work: keep only files no work order changes.
  Also notes-api-stale-knowledge (arm line 103, 9/9): the review ordered the change M2.30's check had forced to be undone,
  the file was kept, and the product shipped against its own README.
  Review: `reports/product-reviews/2027-01-02-m2-medium-1-whole-third-and-three-small.md`.
  Another case: notes-api-php (arm line 124), held for two findings at 09:36 JST on 01-02, two work orders with no file, 12
  minutes, both findings shipped. Review: `reports/product-reviews/2027-01-02-m2-signups-api-notes-api-php-fourth.md`.
  Another: fullstack-bookmarks (arm line 128, 8/8), held at 10:42 JST because its README's start line fails ("DATA_DIR is not
  set"). No file was handed out and it shipped so. The release gives `start.sh` a `DATA_DIR` default on other runs; see
  why not here. Review: `reports/product-reviews/2027-01-02-m2-notes-api-js-fullstack-bookmarks-fourth.md`.
- M2.33 A test-only package blocks a release as one that ships. medium-2's third chain, part 1, passed 47 of 47 locked
  tests and was released, but counts as not delivered, so part 2 never started. The blocking gaps are advisories on
  `python-jose` and `ecdsa`, which only `requirements-dev.txt` brings; the product uses `pyjwt`. Cause: a builder
  installed the package at 20:24 JST on 01-01, before any manifest named it; `stack-facts.json` stored it as not for
  development, and later installs of the same packages did not classify it again. Fix: `advisories.release_gaps` decides
  what ships from the manifests at release, including packages that only a development package brings; a stored
  answer is never used for that. Also say on the run when a chain stops: the run reads "completed" and no record says
  that the next part will not start.
- M2.34 The plan check asks a builder to own the acceptance test file. The specification plans a file under `acceptance/`
  by its own name (`bookmarks.spec.js`), the sprint's scope repeats it, and the QA stage writes the suite under other
  names. The check then finds a file that "no work order lists" and sends the lead's plan back, usually twice, and hands
  it out unchanged or with a second acceptance file added. By 00:42 JST on 01-02: 188 rejections in 44 of the 128 runs
  with a transcript since the restart, and 809 minutes of the lead's model time after them, about 18 minutes a run (70 at
  most). Nine runs were also sent back for `unit.xml`, a test report. Fix: in
  `work_orders._files_the_sprint_names_and_nobody_is_given`, leave out a file the scope or the specification puts in
  the locked suite's folder, and a file in the test results folder; the specification should not name suite files
  at all. It changes no product, so it should cut time and no score.
  The other side of it: in medium-2's chain 3, part 2, the lead made a work order for the locked suite and gave it no file,
  and the plan was sent back twice for that. Drop a work order that owns only the locked suite instead of rejecting it.
  Also files the product makes when it runs: medium-2 whole (05:38 JST on 01-02) was sent back because no work order lists
  `jwt-secret.txt`, which the specification has the service create in its data folder. Leave out a path under a folder
  named by a setting.
- M2.35 The check for behaviour the brief never asked for reads the list of what is not built. notes-api-csharp (9/9):
  "The specification adds soft delete" quotes a line that begins "Defers (not built, not stubbed)", and a ruling was
  spent on it. Skip a sentence or list whose heading says deferred, not built or out of scope.
  Review: `reports/product-reviews/2027-01-02-m2-notes-api-csharp-second.md`.
  Also notes-api-ruby (9/9): "adds a rate limit", from the list after "Defers, per the intake".
  Third and fourth: notes-api-go (arm line 119) and polls-api (arm line 126), the same rate-limit line in both reports.
- M2.36 A defect from the acceptance suite stays open after the whole suite passes. web-todo-react (10/10): "12 acceptance
  tests stop at a shared step" went to a fixer after the suite had passed 14 of 14, came back "unverified", and counted
  as open when the sprint was planned again. Close such a defect when the tests it names pass, before any fixer is sent.
  Review: `reports/product-reviews/2027-01-02-m2-web-todo-react-second.md`.
  A review finding too: tasks-api (arm line 113, 10/10) was held for a missing unit test, the hold built it, and the finding
  still shipped as open, so the verdict was "with known defects". Review: `reports/product-reviews/2027-01-02-m2-tasks-api-third.md`.
  Third case: notes-api-go (arm line 119, 9/9). The release hold built the JSON 404 and 405 answers and `server_test.go`,
  and the report still says neither exists. The run also shipped two compiled files, 19 MB (see M2.22, what a run created).
- M2.37 A run that builds on existing code never runs its unit tests. The test round's command comes from
  `.harness/stack-pack.json`, and a project that already has its manifest (`scaffold.already_set_up`) gets no such file.
  Every round then logs "unit tests not recorded" and passes on the locked suite. In the 72 hours to 03:10 JST on 01-02
  this was so for all four chained part 2 runs that reached a test round and all five runs of the two `-api-change` briefs;
  the three notes-api-stale-knowledge runs, whose seed carries the file, were measured. The failures first show at
  release, in the CI replay, which holds once: medium-2's third chain, part 2 (56 of 56 locked tests), shipped
  `tests/test_orders.py` with 6 failures and 24 errors, and an earlier chain stopped at part 2 on `npm test` the same way.
  Fix: an existing project gets the record too, marked as not scaffolded, with its commands proven by running them once;
  a part carries it over from the part before. A missing unit command is an open gap at the test round, not silence.
  Every check that reads the record is off in these runs as well: list them and test one continuation run end to end.
  Review: `reports/product-reviews/2027-01-02-m2-medium-2-chain-3-part-2-signups-api-third.md`.
- M2.38 A repair of wrong locked tests is undone because the suite runs fewer tests. isbn-lib (arm line 111, 9/9): all 8
  failing locked tests were faults in two pieces the tests share, a builder of inputs and one table row. The second repair
  brought the suite from 99 of 107 to 101 of 102. `suite._no_worse_than` also asks for as many tests as before, so the harness
  called it worse and put the wrong suite back; two more fixers went to a correct product, and three criteria shipped as
  unproven. Fix: a repair of a test called wrong is judged by its failures and by the tests it was not sent for, which
  must still run and pass; fewer parametrized cases of a test named for repair is not worse by itself. When failing tests
  share a helper or a table, the repair is of that piece, with every test that uses it in scope. A test called wrong goes to
  no product fixer. Review: `reports/product-reviews/2027-01-02-m2-isbn-lib-splitbill-cli-third.md`.
- M2.39 A command that runs in its own container is refused for the worker's memory. At 04:39 JST on 01-02, with eight runs live
  and a score just started in the worker, `resources.enough_headroom` refused three commands of medium-1 whole, an install
  among them (6.9 of 8 GB in use). In container mode the command has a limit of its own, and the worker holds only its
  client; the memory to ask about is the machine's. First time in 72 hours; the agent ran them again within a minute. Fix: in
  container mode read the engine's free memory, and wait briefly before refusing. Slab memory the kernel can
  reclaim counts as used today. Scores should run outside the worker.
  Second time: 07:09 JST, three commands of openhours-lib, two scores just started. Scores now wait for one another.
  Third time: 09:19 JST, three commands of notes-api-php with no score running (7.4 of 8 GB). The eight busy worker
  processes hold 430 to 590 MB each after 21 hours, and a compiler started beside them takes 330 MB more. Nothing was
  killed. Also see what a worker process keeps from one run to the next.
- M2.40 The test writer ends its reply while still thinking, and the harness takes that as the end of its work. The reply
  has about 16,000 tokens of reasoning, no text and no call; the next request then asks for the closing report and forbids
  writing files, so a whole round passes with no test written ("proved nothing"). In the 66 hours to 05:10 JST on
  01-02: 31 such replies of the acceptance author in 23 runs, 91 minutes of model time, 30 of them followed at once by the
  closing report; 3 more of the architect. openhours-lib (arm line 120) and medium-2 whole each lost their first two rounds
  this way. Fix: a reply with no text and no call, from a stage that still owes files, is no answer: ask again in the same
  conversation for the first file, with thinking off or held short. Do not count the round. A claim of files nobody wrote is
  likewise no answer. Count with `empty-replies.py` (loop scripts folder).
- M2.41 A stage on a large product reads the same files again after every summary. medium-1 whole, one testing work order,
  05:16 to 06:07 JST on 01-02: 70 replies, 48 of them file reads, for 5 writes. The project's files are 560,000
  characters against a budget of 184,800, so the stage's memory holds only digests, and each of its 10 summaries left "0
  files whole"; the files it was working on had to be read again. Two other testing stages of the run show the
  same. Fix: a summary keeps the files the work order owns and the ones edited or read last, whole, up to a share of
  the budget. Measure with `OLD_MESSAGES_FOLDED_WHEN_NEEDED` (LF.2461), which should make summaries rarer.

- M2.42 A product is changed to satisfy a test already ruled wrong. hours-cli (arm line 117, 9/9): one locked test leaves
  its own fixture's `Acme` line out of the expected report. A repair sent for two other tests corrected it, and the
  harness put the wrong version back three times ("the repair was not sent for"). The dispute then ruled the test wrong,
  but past the cap (`contested_tests.py`), so it stayed locked; four minutes later a fixer made the product skip such
  lines. The shipped program silently loses those hours (3.5 reported, 4.5 worked; checked by running it). The review's
  fix was undone because it broke the wrong test, and two correct unit tests were skipped at release. Hidden tests miss
  it. Fix: a test ruled wrong is never given to a product fixer and never counts against a fix, past the cap or not; a
  correction to a test outside the repair's list goes to the dispute instead of being put back unseen.

- M2.43 Typed pages are built without a type check, so a page whose parts do not fit together goes to the fixers as a
  puzzle. medium-1 whole: the app shell hands the sign-in screen `onSignedIn`, the screen calls `onAuthenticated`, so
  signing in through the page does nothing. Three page tests failed at every round from the first; fixers rewrote the
  screen at least four times without the shell, and at 07:23 JST on 01-02 the run put off registering, signing in and
  creating a task (AC-1, AC-2, AC-26). The code review named the cause. One `tsc --noEmit` run on the product names it
  first, with more than 20 other errors. The stacks' `build` is `vite build`, which drops types unchecked, and their
  packs declare no `typecheck`: all five of `fullstack_frameworks.py` and `browser_svelte.py`; also see whether the
  two TypeScript packs of `node_programs.py` check anywhere. Fix: every typed pack declares its type check; the harness
  runs it after the work orders and before the first test round, and gives a fixer each error with both files it
  concerns. General rule: a defect at a seam between two files goes to a fixer with both. Likely worth hidden marks.
  The second sprint's build left the seam as it was: at 09:30 JST all 12 failing tests of 67 stopped at that step. The fix
  at 09:35 changed the shell too, and the type check is clean after it.
  The same step then failed for another reason (M2.21, medium-1 case), so not all of these tests are this fault's cost.

- M2.44 Names sorted "from A to Z" put every capital before every small letter. league-api, two of four runs (7/8 capability
  each, 9/9 hidden): "Zebras" comes before "ants", by choice, so that the order does not depend on the locale. Fix, as
  general guidance to the specification and the test writer: an order a person reads ignores capitals unless the brief
  says otherwise; a plain comparison breaks ties. One test sorts names that differ in capitals. Reviews:
  `2027-01-01-m2-web-todo-league-api-second.md` and
  `2027-01-02-m2-league-api-fourth.md`.

- M2.45 A product was given up with one character missing, because the fixer could not change the file the fault was in.
  pantry-api, 11:46 JST 01-02 (the two-rounds stop on): 0 of 10 tests in three rounds, then "stop the run". The schema file
  has no `;` between its two statements, so the database refuses both at start (`near "CREATE": syntax error`) and
  nothing answers. Three causes, each in general form:
  1. The step that picks the file to change is given a map of what each code file defines. The schema file was not in
     that request at all, so it named the file that reads it, twice. The second request did not say that a fix there
     had just failed. Fix: list every product file, data files too (schema, templates, settings), with those
     the failing file reads; after a failed fix, give the earlier answer and what it changed.
  2. The fixer is told "Correct one file of this product". It was shown the schema file, and the second fixer wrote the
     cause in its docstring, but it could only rewrite the file it was handed. Fix: let it name another file it was shown,
     and have that one rewritten in the same round.
  3. The two-rounds stop then ended the run, 2 min 40 s after the first test round, with no new plan. Fix: the stop never
     fires while no test has ever passed, or the product does not start; such a sprint is planned again as without it.
  Second case, for 1, medium-2 whole: every `PATCH /products/{id}` was refused with 422 from at least 11:30 to after 12:55
  JST, 48 of 57 tests in four measurements. The fault was one line of a schema in `validation.js`. The choosing step named
  the schema (`productPatchSchema`), but the route file that imports it, and the harness accepted that because
  the name appears in the file. Two rewrites of route files changed nothing; a fixer free to open files corrected it.
  Fix: a named symbol brings in the file that defines it, ahead of files that only use it.
  Until 3 is built, the stop must not be switched on outside the queue.
  Each part gets its own test, proven to fail on the old code.

- M2.46 Examples in a brief were read as the whole rule. hours-cli, one of four runs (quality 4/6, silent loss): "If a line
  is wrong, like a time of 25:00, an end before the start or no client, don't guess" became "the only three reasons a
  line is rejected", so 30 February is billed and `--month november` is an empty report with exit 0. Intake asked
  what else counts as wrong and answered "nothing added". Fix, as general guidance to intake, specification and
  test writer: words such as "like", "such as" and "for example" open a list; a value of a stated shape that cannot exist
  is wrong too, in the input and in an option; one test holds a case the brief does not name. And an assumption that
  accepts bad input silently is named in the verdict. Review: `2027-01-02-m2-hours-cli-fourth.md`.
- M2.47 The release called `npm link` a broken promise (exit 226) because the sandbox's default install folder is
  read-only. The locked test of the same command uses a writable folder and passes. Same run. Fix: run
  interface commands at release with the same writable folders the locked suite had, and report a refusal by the sandbox
  (a read-only or full disk) as not checked, never as a defect.

- M2.48 The harness asks for two things that cannot both hold, again (LF.2305 was an instruction only, and was not followed).
  notes-api-ruby, open at 12:40 JST 01-02: the specification says a `body` that is not text "is stored as "" ... never
  refused -> 201", and a unit test holds it. The edge check wants it refused, because the note's `body` is a string. Each
  fix undoes the last (fixed, left open, fixed, left open). All 12 locked tests have passed since 11:35, and the sprint
  has been planned again twice over this one finding. The brief states no rule for it. In this Measure run ten runs
  have a finding of this kind; how many of them contradict their specification is not counted yet.
  Fix, in code: before the suite locks, compare each criterion that accepts a value of the wrong type with what the edge
  check will ask, and send the line back once. If it stays, the check follows the specification and the finding is
  a note. Same rule for any harness check: a finding that contradicts a stated criterion never holds a sprint.
  Outcome: 9/9 in 250 minutes (48 to 124 in its earlier runs). At 13:23 the product was changed to refuse the value,
  against its own specification, with a message that does not fit, and four shipped unit tests kept names that say "still
  answers 201". A fix that turns a test's expected result round renames the test too. Review:
  `2027-01-02-m2-notes-api-ruby-fourth.md`.
  Second proven case: guestbook-app (arm line 141, 9/9). The specification says a `created_at` in the request is ignored;
  the edge check wants a bad one refused. A fixer added the refusal, the code review's fix removed it, and the probe then
  helped to make the product "not deliverable". A field the specification says the server sets or ignores is not probed
  for bad values; a 2xx answer that does not hold the sent value is no finding.

- M2.49 A test a fixer showed to be impossible was never judged (shipped so: 20/20 but "not deliverable"). medium-2 whole, 12:51 JST 01-02: the clerk test orders one
  unit of a product, then expects the product to be exactly as before, stock included (10 expected, 9 found). The fixer
  quoted the line and changed nothing, and the log said "the QA lead judges it first". The dispute at 12:54 was shown
  six other failing tests, its most at once, and ruled none wrong, so the test stays locked and the sprint cannot be green.
  Fix: a test a fixer declares impossible, with the line, is first among those shown; the dispute's record says which
  declared tests it did not reach, and those are shown next.

- M2.50 The check that finds "the specification says opposite things" still reports agreement as conflict. In this Measure run 61
  of 147 completed runs hand over 159 such lines (counted 01-02 13:45 JST). The seven of notes-api-rust were read: no quoted
  pair disagrees. The fix log has at least eight fixes of single wordings (LF.1633, 1679, 2028, 2190, 2196, 2201, 2212,
  2310). Review the design instead: the pattern match only proposes a pair; one short model call is shown both full
  statements and must write the two results one input would give; only a pair with two different results is a finding,
  and only such a finding reaches the design review or the delivery. Replay it on the stored 159 before building: if
  it confirms almost none, remove the check.
  The check "one command gives two results by the order of its options" has the same fault: on accesslog-cli (arm line 151)
  the second line says "the same one line as ...", and the finding held the specification back twice as product-breaking, 12
  minutes. The only run of this Measure run with it. Compare two outputs only when both are literal text.
- M2.51 The delivery said "every locked test passes at release" with two of 92 failing (textkit-lib): the failing tests belong
  to a deferred criterion, which the count leaves out. The line is in 25 completed runs; how many are untrue is not
  counted. Fix: say it only when no locked test fails, else "every locked test of the criteria not deferred passes",
  with the number that fail. Review of both: `2027-01-02-m2-textkit-lib-notes-api-rust-fourth.md`.

- M2.52 A database the brief asks for cannot be used from a fresh install. medium-1 asks for PostgreSQL when a database URL is set;
  three of four finished whole runs shipped with no driver in any dependency file (17/17 hidden each time, as no
  hidden test covers it). In the last, the specification left it out "because no database server can run here". The
  check (LF.2134) finds it at release and only writes a note. Fix: run that check on the specification's dependency
  list and after the work orders, as a defect for the builder; at release a missing driver holds the release once. And
  tell the architect: what cannot be tested here is still built, and named as not tested. Add a hidden test that installs
  from the dependency files and opens the configured engine. Review: `2027-01-02-m2-medium-1-whole-fourth.md`.

- M2.53 Good fixes are undone for a test known to be unstable. fullstack-reading-list, 01-02: "filtering does not change the finished
  count" failed at 13:07 JST on the very product that had passed 27 of 27, and at 13:50 the harness recorded that it passes
  alone and fails in the whole suite on one product: "unstable". From 14:02 to 14:34 it then undid four fixes whole and
  the product half of a fifth, each for "breaking" that test among others or alone. The test reads the count once,
  straight after moving a book, and holds the page to that number, so a count that is a moment late fails it. Fix: a test
  the harness has seen both pass and fail on one product never undoes a fix; before any undo, a broken test is run again
  on the product before and after the fix; and the unstable test goes to its repairer, as a wrong one does, with both
  results.
- M2.54 A web server the harness started wrote into a folder really named `~` inside the product (roombook-api:
  `~/.gunicorn/gunicorn.ctl`; not tracked by git, so not shipped). Some command of the harness runs with a home that is not a
  path. Find which, give it the run's own home, and add `~` to what the release refuses (M2.22). The scorer crashed on
  the socket and is fixed (LF.2465).
- M2.55 A release hold for a failing test command does not say which test fails (notes-api-stale-knowledge, arm line
  139, 9/9 and "not deliverable"). The hold quoted runtime warnings and was cut off before any test name; its work
  cleared the other failing tests, and the product was released with one still failing, a real fault (a number as `body`
  answers 201, the specification says 400). Fix: the evidence of a hold starts with the failing tests and their
  assertions, through the unit-test reader, not the raw output; and when a hold leaves a short list of named unit tests
  failing, each goes to one fix of its own before the release. Review:
  `reports/product-reviews/2027-01-02-m2-notes-api-stale-knowledge-fourth.md`.
- M2.56 The interface contract names a page element by its HTML id, and the region check reads it as the accessible name
  (guestbook-app, arm line 141, 9/9 but "not deliverable": `list "entries-list"`). The list is always on the page; three
  fixer attempts and a second plan could not close the finding, and its text never says the name is what is missing. Six
  runs with kept transcripts have a finding of this check; two or three of them (`bookmark-list`, `entries`) look like ids
  too, not checked one by one. Fix: when the specification is checked, a contract name that the same specification uses as
  an id (`#entries-list`) goes back once for the name a person reads; in the region check, an element of the right role
  whose id is that name counts as present, and a finding says "the list has no accessible name" when that is the cause.
  Review: `reports/product-reviews/2027-01-02-m2-guestbook-app-fourth.md`.
- M2.57 Worked examples with wrong figures pass through the specification and the README (splitbill-cli, arm line 142,
  10/10). The specification's contract gave wrong balances for the brief's own sample; the locked tests had them right.
  The README copied the wrong ones, its repair made a new wrong figure, and the release called the product in breach of its
  contract. Fix, in code: run each README example whose command and input file are in the product and compare the
  output, before the milestone review; and when a contract line's output contradicts a passing locked test of the same
  command and input, the contract line is corrected and the product is not blamed. Review:
  `reports/product-reviews/2027-01-02-m2-splitbill-cli-fourth.md`.
- M2.58 The check "a test reads `PORT`, which only the server is given" reads the suite's own server script as a test
  (web-todo, arm line 140). The suite's configuration starts `node e2e/serve.mjs`, and that file is right to read `PORT`.
  The finding sent a locked suite back to its author twice, 14:59 to 16:02 JST on 01-02, before any fixer saw the
  product's real failures (6 of 12 tests). Once in the decisions kept from this Measure run. Fix: the check reads only
  files the runner collects as tests and what they import, never the file the suite's configuration starts; and a
  finding that names the same line after a repair does not send the suite back again.
- M2.59 A virtual environment an agent made inside the project was taken for product code (wordstats-cli, arm line 143:
  `.venv-probe`, 506 files and 191,198 lines committed). The language service reported six defects in the packaged
  installer's own code; fixing them took 23 minutes, 15:31 to 15:54 JST, until a fixer said the folder is not the product's
  and removed it. Fix: a folder that holds an environment or installed packages is known by its content (`pyvenv.cfg`, or
  the stack pack's list), not by the name `.venv`; it is never committed, listed to a model or checked. The agent had
  deleted only `pyvenv.cfg`, so a folder that is mostly installed packages counts as well. One shared list for every reader
  (`unfinished_build`, `language_service` and `dependency_drift` each have their own).
- M2.60 The suite's dry run against a stand-in calls a correct test broken (medium-2 whole, 09:22 to 10:55 JST 01-02, 93
  minutes, two repairs). The stand-in answers every request alike. A test of two orders at once looks for the refused one,
  finds none and stops with a TypeError in the test's helper; the harness says "it fails the same way on every product".
  The author first added an assertion, which the dry run also stubs, then code that exists only for the dry run. Fix: a
  TypeError on a value looked up among the product's answers (`find`, `filter`, an index) is not the test's own fault; such a
  line is noted, not sent back, and judged by the first real run. Counted 01-02 18:12 JST: 6
  locked suites sent back by the dry run in 5 runs, 3 of them (2 medium-2 runs) for the two-orders-at-once test; the other 3
  are to be read. By cause, all suites sent back in this Measure run: dispute 97, other checks 11, dry run 6, `PORT` 2. Review: `reports/product-reviews/2027-01-02-m2-medium-2-whole-third.md`.
- M2.61 Locked tests that contradict the specification's own text bend a right product (fullstack-reading-list, arm line 134:
  **8/10, a silent loss**; its three earlier runs 10/10). The contract fixes the region's text as `Finished: N` and the first build
  showed it. Seven lines of the locked suite demand the bare number, so a fixer removed the word, and the page shows a lone
  `3`. A plan that put it back was undone as worse. Later a dispute's repair made one test expect `Finished: N` while the
  others still demand `3`, and it was locked without a run: no product can pass that suite. Fix, in code: (1) before the
  lock, compare each whole-text expectation on a named control with the text the contract fixes for it; a contradiction goes
  back to the author; (2) a repaired test is run on the product before it is locked, and if it fails where the old one
  passed, or asks for another text of the same control than a passing test does, it goes back once; (3) a fix that
  removes text the contract fixes is not accepted, the test goes to the dispute; (4) an open deviation from the contract that
  a person sees on the page counts as a known defect in the verdict. Same family as M2.42. Review:
  `reports/product-reviews/2027-01-02-m2-fullstack-reading-list-fourth.md`.
- M2.62 Single words read out of their sentence hold a specification or a sprint (dupes-cli, arm line 149, 10/10; three such
  findings, about 36 of its 158 minutes). (1) "The specification never mentions a capability" took `conveys` from a success
  measure; 30 of the 71 workspaces kept have this finding, for words such as `usable`, `largest`, `laptop`. (2) The last check
  before the end read "a family archive" as an action the user must have, and the out-of-scope list as its deferral: a further plan, then
  an escalation, and the product shipped "with known defects" it does not have (9 of 71 have a finding of this check, not all
  false). (3) The size shown to people with one decimal was called "output a program reads", twice (39 of 71; this check also
  finds real losses). Fix: (1) and (2) count a word only where it is an action of a user or the program; (3) a value the
  specification gives for people to read, beside an exact one for programs, is no finding. Review:
  `reports/product-reviews/2027-01-02-m2-dupes-cli-fourth.md`.
- M2.63 An answer that breaks the connection is seen by no test (notes-api-change, arm line 148: **13/14 and 7/8, a silent loss**). The
  delete route answers 204 with a stated length of 0 and a body of `{}`; the server closes the connection, and the next request of a client
  that keeps its connection open fails. Reproduced. The locked suite opened a connection for each request, and the harness's probes
  skip a request whose connection drops. Fix: one check on a kept-open connection, after each kind of answer; a drop that
  the answer did not announce, seen twice, is a defect with its usual cause. Review:
  `reports/product-reviews/2027-01-02-m2-notes-api-change-fourth.md`.
