# Fable deep review of the frozen week: synthesis

2026-12-30. Week reviewed: 12-23 08:55 to 12-30 about 07:00 JST. All times JST.
This report joins six angle reports (`2026-12-30-fable-frozen-week-arms.md`, `-honesty.md`, `-time.md`, `-stages.md`,
`-platform.md`, `-medium.md`, all beside this file). I checked their main claims against `data/bench`, the arm queue,
the database, the worker's workspaces and the source. Read-only: nothing was started, stopped, scored, deployed or
changed, and no model was called. "Checked" below means I reproduced the figure myself. "Not re-checked" means I rely
on the angle report.

## 1. What the week showed

One set of numbers, all checked against `data/bench/*.json` and the `runs` table.

| | |
|---|---|
| Scored runs started from 12-23 08:55 | 317: 300 small-brief runs in 39 families, 17 medium runs |
| Ended | 285 completed, 32 failed (4 of the 32 are still `paused` in the database) |
| Small briefs, every hidden test passed | 283 of 300 runs; 2,729 of 2,817 hidden tests (96.9%) |
| Verdicts of the 285 | 144 delivered, 78 with known defects, 48 with cuts, 15 not deliverable |
| Silent losses | 18 of 285 (10 lost a hidden test); 17 real, one is a scoring-rig miss |
| False alarms | 14 of the 15 "not deliverable" runs lost nothing |
| Failed with every hidden test passing | 19 of 32 (10 of them stopped on the whole-run budget) |
| Medium briefs | 1 of 17 delivered; 10 of 17 left a product that passes every hidden test |
| Queue runs (the arm test) | 304 started, 303 scored |

**The week was not one harness version.** It ran on six: 57de4b64 (30 runs), 1c95d483 (18), b8430861 (6),
c25e5891 (69), cba9b18e (164), 30c00827 (30). 29 runs are marked `mixed_versions` (27 queue runs and 2 medium runs).
Only 2 of the 27 span the 12-29 18:47 deploy; the other 25 span the four deploys of 12-23 to 12-25. The shared brief
said cba9b18e from 12-23; `docs/STATE.md` had it right. 164 of 317 runs (52%) started on cba9b18e.

Where the six reports give different figures, and which I accept:

- **Runs on cba9b18e:** 164 (honesty, platform), 163 (time, read when one record was missing), 153 queue runs plus 2
  mixed (arms). All are the same fact. Accept 164 of 317, and 155 of the 303 queue runs.
- **Suites locked with review notes open:** 170 of 283 (the completion notes; honesty says 171) or 252 of 283 (the lock
  decision's own text; stages). Both are right for their source. Losses: 10 of 170 against 8 of 113, and 15 of 252
  against 2 of 31. Either way the note predicts nothing.
- **Where the 17 real losses start:** honesty counts 5 wrong locked tests, 8 specification rules, 2 untried
  refusals, 1 filtered finding, 1 start line. Stages counts 11 from the specification, 4 wrong expected values, 1
  workaround, 1 unknown. They overlap (a wrong test often copies a wrong specification line). Accept: about 10 of 17
  start in the specification, 5 show the product bent to a wrong locked test, and the builder started none.
- **Arm A and time:** the time report says arm A costs no time; the arms report says +12.6 first-pass minutes (clear
  of zero) and about 14 model minutes for its own stages. Both hold: its stages cost about 14 minutes and total
  active time did not measurably move (+1.8, -17.9 to +21.5).
- **Brief-only examples (LF.2350):** honesty says "never measured"; stages says it "failed its replay gate". Stages is
  right (section 4).

The picture in one paragraph: on a small brief the harness nearly always builds a product that passes the hidden
tests (97%). What it cannot do is say truthfully which ones do not. "Not deliverable" was wrong 14 times in 15, and
the share of runs that lost a test is the same under every verdict (6% to 8%). The losses are decided before any code
is written, and every later check agrees with the first reading of the brief. On a medium brief the model can build
the product (10 of 17 at full hidden marks) and the harness's own stop rules then refuse it.

## 2. What works (keep)

- **Arm D, unit tests run when written.** "Delivered with cuts" fell from 31 of 152 runs to 16 of 151 (checked: -10.1
  points, -18.2 to -2.0). It acted in 143 of 151 on-runs. No hidden-score cost.
- **Arm E, specification sized to the brief.** About 24 fewer active minutes a run and 12% fewer output tokens, with
  hidden score unchanged (-1.5, -5.1 to +2.1; checked). Silent losses 5 of 151 against 13 of 152 (checked). Treat the
  honesty gain as a lead only: the week's commonest invented rule (the splitbill rounding) was written with E on
  too.
- **The stack packs.** C#, Go, Java, PHP, Ruby and Rust: 495 of 495 hidden tests in 55 runs. No language is worse on
  a pack. What differs by stack is time and false alarms, not score.
- **Sealed command containers (U2).** No measurable time cost. One failed run is tied to them and its fix is built
  (LF.2372).
- **LF.2376** (the false foundation smoke). After it the first medium run was delivered.
- **The acceptance suite on medium briefs.** It caught real defects the hidden tests also catch (a deleted record
  still read back; a stranger reading another person's record), and page defects the hidden tests cannot see.
- **The mechanical waste counters.** Identical calls 2.8%, tool failures 2.2%, 15 replies lost to length in the
  week. Stop spending fixes here.
- **Going from ten runs at once to six** ended the memory kills (none since 12-27).

## 3. What fails, ranked by score and honesty cost

1. **A wrong locked test, and the product is rewritten until it passes.** 5 of the 9 real delivered runs that lost a
   hidden test. Checked: where a candidate rewrite was kept on an acceptance defect, 6 of 21 runs lost a test (29%)
   against 11 of 262 (4%). In two of the five the project's own unit test held the brief and was rewritten to agree
   with the wrong test.
2. **The specification adds or narrows a rule the brief does not state.** About 8 runs (6 of 8 splitbill-cli runs,
   signups-api twice, openhours-lib, league-api). The intake had asked the very question in 5 of them and answered
   "nothing added" (1,122 of 1,302 intake answers are that; checked). The same class was the largest on 12-16 and
   12-22. Prompt rules have not moved it.
3. **False alarms the harness causes itself.** 14 of 14 checked by their blocking note: 4 a dependency advisory with
   a one-line fix nobody applied, 3 an edge probe, 2 a probe of writes at once, 2 no acceptance suite locked, 2 the
   replay's own network, 1 the harness's own log files. At least 9 are the harness's limits, not the product.
4. **Medium briefs: five stop rules that refuse a working product.** 6 runs stopped by the foundation rule (5 of the
   8 medium-2 runs, where all 53 lost hidden tests are), 4 by the budget, 1 by the "more than half" count, 1 by the
   cap of three escalations. A stop then delivers sprint 1's commit, 4,800 to 7,400 lines behind the workspace.
5. **A pack that exists is missed.** 37 of 300 small runs took the custom setup because "no framework" was written as
   a sentence (reproduced, section 4). They are slower and two of them failed outright.
6. **The platform decided about 10 of 300 small runs and 4 of 17 medium runs:** memory kills in the Docker VM, a
   worker pool that stopped growing, a start blocked by the nightly backup, a resume with no checkpoint.
7. **A start line that works only on the building machine.** One run, 0 of 9, delivered as good; the second case in
   two weeks. The scorer also runs products inside the worker with the worker's environment.
8. **Budget stops of finished products.** 11 budget stops; 10 had passed every hidden test (checked). 8 came before
   the paced clock, 3 after it.
9. **Fixing that closes nothing.** 43% of fix rounds closed no defect (not re-checked). It costs time, not score:
   run length and hidden score are unrelated.
10. **The measurement itself.** Six versions; an arm tool that compares the week with earlier weeks; failed runs with
    full marks, and capability losses under "delivered", counted nowhere.

## 4. Corrections

### To the six reports

| Report | Claim | What I found |
|---|---|---|
| Honesty | The brief-only examples (LF.2350) were "never measured" and are the best single fix, catching 10 to 13 of 17 | They were replayed offline on 12-22 and **failed their gate**: 11 of 20 losses caught, but 23 of 48 clean runs falsely flagged (`reports/research/2026-12-22-brief-examples-replay.md`; plan 3.00, bundle f). The idea is right; as built it would add about one false alarm in two runs. See plan item 3 below |
| Stages | Arm figures "hidden -1 point, second-pass +15.7 minutes" for arm A, and "-1, +1, -2, +2" for the four arms | These are `loop.sh arms analyse` without `--commit`. I ran it: "958 scored runs", off groups of 452 to 817. It compares the week with earlier weeks. Inside the week arm A's second pass is -14 minutes (not clear of zero) |
| Stages | 28 runs kept a candidate rewrite on an acceptance defect, 7 lost | On my stricter reading of the fix journals: 21 runs, 6 lost. Same direction, same conclusion. Two of the six (splitbill) lost for the specification's rule, not the candidate |
| Time | Arm A "every hidden test passed -5 points" | Reproduced (-4.5, -9.7 to +0.8), and hidden score -4.2 (-7.8 to -0.6). It is not arm A: seven queue runs scored near zero, five with A on, and in none did A act. Without those seven and the guestbook rig miss: -0.7 (-1.9 to +0.6) |
| Platform | Two of the four notes-api-java false alarms "are items 51 and 56" | All four have one blocking note only: the `tomcat-embed-core` advisory (checked with `completion_verdict.is_blocking`) |
| Platform | The pack fix moves those runs "from 86% to about 99%" hidden | The routing fault is real (below). The size is overstated. Of the 7 custom-setup runs short of full marks, one is caused by the route for certain (the image chosen for the setup), two more possibly; the other four have causes filed elsewhere (plan items 23, 38, 42 and the league list shape). Expect 9 to 27 hidden tests back in a like week, not 40 |
| Medium | "One medium run was delivered whole" | Right. run-927bfecd: completed, "delivered with cuts", 17/17, 6/6, on cba9b18e. The 12-29 review's "none accepted whole" is wrong for medium-1. (Its "32 of 32 criteria" not re-counted) |
| Stages | A helper script was left in the worker at `/tmp/digest.py` | Not there now (checked) |
| Arms | The verdicts for D, E, C and the tool fault | All reproduced |

**The pack-routing claim, reproduced.** 45 small runs took the custom setup. I ran the real `_pack_that_fits` on each
run's recorded stack with its recorded kind. All 45 return no pack. With the framework field set to "None" and the
rest unchanged, each returns a pack. 8 of the 45 chose Falcon, which no pack covers; the other **37 of 300** would
have had `python-library` (22), `python-http-api` (4), `node-http-api` (3), `browser-javascript` (5),
`fullstack-node` (2) or `node-cli` (1). The fields are sentences such as "None — pure standard-library Python module
(the brief mandates ...)". In families that ran both ways: custom setup 281 of 326 hidden tests and 7 of 37 runs
short; pack 496 of 503 and 2 of 55.

### To the plan (`docs/improvement-plan.md` 3.00)

| Item | Finding | Do |
|---|---|---|
| 1 (an open finding blocks the lock) | No support. 60% to 89% of runs lock with notes open and lose at the same rate as the rest (6% against 7%). It would add authoring rounds to most runs for nothing. Honesty and stages agree; checked | Drop as written. Keep only: a confirmed "asserts a result the brief never gives" finding is binding (7 runs had one on file, 3 lost; checked) |
| 15 | Right case. Its guard needs an open review note, which 4 of the 5 wrong-test runs did not have | Replace with plan item 1 below |
| 23 | The numerals finding was not lowered by the severity filter. Arm C made it a note: "its check quotes neither the brief nor the interface", observed empty, check never run (checked in `.harness/finding-checks.jsonl`). The reviewer had quoted a numbered criterion | Fix in arm C (plan item 10 below) |
| 34 | The locked suite already counted the store around the refused write and passed (stages; not re-checked). The mechanism is not known | Find the mechanism before building the probe |
| 45 | Fits 1 of its 7 cases (the dispute repair that swapped an uneven amount for an even one). In the others the dispute was right or unrelated. Both reports agree | Rewrite as "a repair must keep the test's power"; do not make disputes harder |
| 51, 56 | Both runs were blocked only by the advisory. Fixing either leaves "not deliverable" | Re-file under item 27 |
| 56 (accept a sprint whose only failures are unit tests) | Such sprints are already accepted at an escalation: 28 runs this week, and 5 of them lost a test (18%) against 12 of 255 (5%); checked. The failing unit tests are sometimes the only thing holding the brief | Drop as written. Replace: a unit test failing beside a green suite is judged against the brief |
| 58, 63 | Symptoms of a wrong locked test (the same name created twice with 201 expected; a `python -c` start kept by a repair) | Covered by plan items 1 and 3 below. Keep 58's "a review after every accepted escalation" |
| 5, 8, 24 (arm A refinements) | No product measure moved with arm A | Park until arm A is measured on change requests |
| 21 | The chained-parts switch cannot fire on either medium brief | End the comparison |
| 31 | The note "Built (LF.2373)" under it belongs to item 30 | Move the note; item 31 is not built |

## 5. Decisions for the owner

1. **Make arm D built in (no switch)?** Yes. It is a quality change with a measured gain and no score cost.
2. **Turn arm E on by default and keep its switch?** Yes. It is an efficiency change with a measured saving and no
   quality loss. Its silent-loss rate is read again on the next 300 runs.
3. **Arm A: keep it on behind its switch (arms report) or park it (stages report)?** Off by default, switch kept. It
   does what it was built for (mutation score +0.15, checked), but by design it cannot change the product of the run
   it acts in, and nothing moved. Its one possible value is fewer regressions in a later change request. Measure that
   on about 40 pairs of change-request chains, then decide. The "-4.2 hidden points" is chance, not harm.
4. **Arm C: turn it off?** Yes, now. No measure moved in its favour, it did nothing in about half its runs, and its
   quoting rule dropped the one finding that named a lost hidden test without running its check. Rework it as two
   switches before any new test.
5. **LF.2338 (unit tests repaired beside a green suite) stays on by your 12-22 decision but has never had an off
   arm. Make it an arm in the next queue?** Yes, crossed with nothing else that touches unit tests, and only after
   plan item 1's guard is in. It is tied to two of the week's false acceptances.
6. **How many runs at once in the next Measure run?** Four, or alternate days at four and six. The time report finds
   the server's total output flat from about four calls in flight (not re-checked), so the fifth and sixth run only
   lengthen the others. This changes your "six at once" of 12-19 and 12-27, so it is yours to decide.
7. **End the medium chained-parts comparison and run medium briefs whole?** Yes. The switch cannot fire on either
   brief. Spend the lane on four runs of each medium brief after plan item 5 is deployed.
8. **What "frozen" means next time.** Proposed rule: the first queue line starts only after the last planned deploy;
   any deploy ends the Measure run and starts a new one. This week had four deploys in its first 48 hours and 148 of
   303 queue runs are not on the final version.
9. **Still open from 12-22, yours only:** a backup key (the off-disk copy is plain and holds no products or
   transcripts), and how long a scored run's checkpoints are kept (they are 99% of a 24 GB database).

## 6. The after-week fix plan

Ranked by expected effect on hidden score and on the honesty of the verdict, then time. Twelve items; each groups
the proposals that are one fix. "Covers" names items of plan section 3.00.

**1. Judge a locked test before the product is bent to it. Always on (bug fix).**
- Evidence: signups-api, splitbill-cli, league-api, numerals-lib and wordstats-cli, one run each: 5 of the 9 real
  hidden losses in delivered small runs. Kept candidate rewrites on acceptance defects: 6 of 21 runs lost against
  11 of 262. Two runs rewrote a unit test that held the brief; one reverted two correct fixes.
- General fix: before a candidate rewrite is asked for a locked-test defect, and before a product fix is reverted
  for breaking a locked test, the test goes to the dispute when any of these holds: a builder's or fixer's blocker
  names the test; a brief-reader finding is open on it; a fix that followed the specification still failed it;
  keeping the change would newly fail a unit test of the same behaviour. The judge is shown the brief's sentence
  and both tests and says which the brief supports. A unit test failing beside a green suite is never rewritten
  until that ruling exists.
- Test that fails on the old code: a locked-test defect at its second failed attempt with a build blocker naming
  the test; old code calls the candidate fixer, new code routes to the dispute. And a unit test holding the brief's
  rule beside a green suite holding the opposite; old code rewrites the unit test.
- Expected effect: up to 5 false acceptances in a like week; about one judge call in a tenth of runs.
- Covers 15 and the first half of 58; supersedes 56; with item 5, covers 4.

**2. "No framework" written as a sentence still finds its pack. Always on (bug fix).**
- Evidence: 37 of 300 small runs in 12 families; reproduced with the real matcher. Two failed outright on the custom
  setup; one family's median active time was 286 minutes against 118.
- General fix: a framework field that opens with a no-framework word followed by a separator or the end is no
  framework, and what follows is explanation, read only for a framework some pack knows by name. Better: the stack
  decision gets a separate note field. Also: the image for a setup with no pack record comes from the language
  table, not a four-row list.
- Test that fails on the old code: the matcher on each recorded sentence returns the language's pack; "None beyond"
  a named framework still does not.
- Expected effect: 12% of small runs back on a pack; 9 to 27 hidden tests in a like week; shorter runs.
- Covers nothing filed; new.

**3. Check the locked expected values against the brief before the lock. Mechanical part always on; the model part
behind a switch after an offline replay.**
- Evidence: three wrong expected values copied from the specification or the plan (numerals-lib, splitbill-cli,
  signups-api); two tests creating the same unique value and both expecting success (league-api); an assertion
  that never reads the product (wordstats-cli); a brief-reader finding on file in 7 runs, 3 lost; a dispute repair
  that kept a test's name and removed its point (splitbill-cli).
- General fix, always on: before the lock, name (a) two tests that create a record under one unique value and both
  expect success, (b) an assertion neither side of which comes from the product, (c) a step that uses a thing the
  same test has just shown absent; a confirmed "result the brief never gives" finding locks the test as contested,
  so its failure goes to the dispute and never to a product fixer; a dispute repair may not swap a test's
  distinguishing input for one the product already passed.
- General fix, behind a switch: one call a test file sees the brief and each test's inputs and steps with the
  expected literals blanked, and fills them in; a difference returns to the author with both workings. This is the
  brief-only reader (LF.2350) reshaped so it cannot invent an interface or a format, the two causes of its 23 false
  flags.
- Gate before any live run: replay over the week's stored first locks. Pass: it flags the three wrong values and
  falsely flags fewer than 1 clean suite in 10.
- Test that fails on the old code: one fixture suite per shape (a) to (c) locks with nothing named; a suite with a
  contradiction finding open sends a product fixer.
- Expected effect: 3 to 5 false acceptances; the size of the model part is unknown until the replay.
- Covers 1 (narrowed), 12, 15's second case, 45 (rewritten), 54; supersedes arm B as built.

**4. Take the harness's own blockers out of "not deliverable". Always on (bug fixes).**
- Evidence: 9 to 12 of 14 false alarms: advisory 4 (notes-api-java), no suite 2 (roombook-api, dupes-cli), replay
  network 2 (guestbook-app, fullstack-reading-list), own logs 1 (roombook-api), edge probe against the
  specification's own rule 3 (polls-api, fullstack-bookmarks, notes-api-js). One medium run lost its verdict to a
  409 read as a length refusal.
- General fix: an advisory with a fix in the same major line is a mechanical defect before release, and pack pins
  are checked in pack conformance; no criteria read means number them from the approved specification or stop,
  never hand on; the harness-folder check reads sources, manifests and start lines only; a fetch failure inside a
  replay install is "not checked", and the hosts a language's native build needs are declared by its pack and
  generate the egress list; the edge probe's rule is held at the design gate, where the specification is still
  cheap to change, and a probe fix is not reverted for unit tests that assert the replaced answer; a 409 is not a
  length refusal.
- Tests that fail on the old code: one per part, each a fixture that ends "not deliverable" today.
- Expected effect: false alarms from 14 toward 3 to 5 in 285 runs, so the level starts to carry meaning.
- Covers 9, 16, 27, 29, 31, 33, 39, 46, 49; corrects 51 and 56.

**5. Medium briefs: stop rules count what was measured, and a stop delivers the best proven product. Always on (bugs
on any brief of more than one sprint).**
- Evidence: 15 of 17 medium runs failed; 9 of the failed left full hidden marks. Foundation stops 6; one with the
  harness's own smoke passing every step (checked). "More than half" counted 4 criteria accepted a sprint earlier.
  The cap of three escalations is run-wide and every sprint ended at one. One helper line outside the judge's
  16,000 characters cost 505 minutes. Seven failures with one cause were repaired one a round.
- General fix: route ownership holds a deferral only for a step the foundation smoke did not pass; a criterion
  accepted in an earlier sprint counts as lost only when that sprint's own tests fail; escalations are counted for
  each sprint; at a stop after an accepted sprint the delivery is the best attempt when it still passes every test
  the accepted commit passed; failures that share one message or one helper line go to suite repair as one fault;
  the dispute is shown the helpers the failing tests import; when the harness's probe of a route succeeds and locked
  tests are refused there, the suite is the suspect.
- Tests that fail on the old code: one per rule (the medium report's items 1, 4, 5, 6 and the stages report's item
  3 give them).
- Expected effect: most of the 9 refused full-mark products become deliveries with their cuts named; the second
  sprint of medium-2 becomes reachable (18 hidden tests).
- Covers 4, 41, 50; ends 21.

**6. The start line and the score are taken as a stranger's machine would take them. Always on (bug fix and
measurement integrity).**
- Evidence: notes-api-falcon, 26 of 26 tests lost under "delivered"; the same class on 12-19. The scorer starts
  each product with the worker's environment (checked: `score.py` drops one variable only), so a product can also
  pass on tools it did not ship, and every scored product sees the worker's secrets' names and values.
- General fix: the stranger replay starts the product with the project's own environment folders off the PATH and
  each tool the start line names resolving first to a stub that says so; scoring and mutation run in the sealed
  command container with an environment built from nothing.
- Tests that fail on the old code: a start file that runs a server by bare name passes the replay; a fixture that
  prints its environment shows a secret's name under the scorer.
- Expected effect: one class of false acceptance and one of unearned pass closed; scoring stops sharing the
  worker's memory.
- Covers 65, 19, part of 26.

**7. The specification may not add a rule on a point the intake left open. Behind a switch, after an offline
replay.**
- Evidence: about 8 losing runs in splitbill-cli, signups-api, openhours-lib and league-api; the intake asked the
  question in 5 and answered "nothing added"; two prompt rules were on in all of them. One overruled bound stayed
  in three places of a specification after its finding was "resolved".
- General fix: each "nothing added" answer is an open point; the specification states its choice beside it and the
  choice may not add a refusal, a rule or a change to a value the brief defines; one call a point quotes any
  statement that does, and only quotes found in the text are kept. Always on, small: a held design finding is
  resolved only when no statement of the overruled rule is left in what the builders read.
- Gate: replay over the week's stored specifications and decisions. Pass: it holds the re-sign-up refusal and the
  remainder rule and falsely holds fewer than 1 clean specification in 10.
- Test that fails on the old code: a decision "may X again? nothing added" beside a criterion "X again is refused"
  passes the design gate.
- Expected effect: up to 6 to 8 losses if the replay passes. Do not ship it on a prompt rule alone.
- Covers 38, 61; item 30's unbuilt half stays filed.

**8. Time is the run's own work. Clock and records always on; runs at once measured.**
- Evidence: 10 of 11 budget stops had passed every hidden test; 3 stops came after the paced clock. The clock takes
  a run's own fastest calls as the model's pace, so a run that never met an idle server calls the load its own
  speed (not re-checked: 3.9 to 16.6 ms a token for one model). No record carries waited or paced minutes.
- General fix: a rolling pace profile per model name and address, kept across runs, or the rate the server reports,
  or an operator-declared pace; waited, paced and reference-pace minutes in every run's record and in every report;
  the bands recalibrated on paced minutes. Behind the existing switch: runs at once sized from an
  operator-declared parallel count.
- Test that fails on the old code: a run whose every call is three times slower than the profile has more than half
  its call time counted as waited.
- Expected effect: no finished product stopped for the server's load; run minutes that compare across days.
- Covers 20 (points 2, 6, 7), 10, 14.

**9. The platform admits, resumes and waits by itself. Always on.**
- Evidence: about 10 of 300 small runs and 4 of 17 medium runs decided by the platform. The watchdog built for this
  is not installed (checked) and reads the host, while the Docker VM is the limit. Every guard that worked is a
  script in a session folder.
- General fix: one admission check (a pool process that answers, memory where commands run, on two readings) used
  by start, resume and the boot sweep; the watchdog installed and reading the VM; a resume with no checkpoint
  starts from the brief; no schema change on a read path, lock and idle timeouts in the database, a lease on queue
  lines, a time limit on every request the loop makes; a stack dump from a pool process that does not report up,
  and only then recycling; the worker's log kept across a deploy; the backup's restore check off the live database.
- Tests that fail on the old code: the platform report's items 3, 4, 5 and 7 give them.
- Expected effect: 3 to 4 runs a week not lost; no run queued unseen; starts work through the backup.
- Covers 25 (deploy LF.2372), 26, 28, 32 (deploy LF.2374), 44, 59, 60, 64.

**10. The arms, after the week. D built in; E on; A and C off; LF.2338 an arm.**
- Evidence: section 2 and the decisions above. Arm C: 23 of 51 judged findings became notes on the quoting rule
  with their check never run.
- General fix: move D to the built-in fixes; E on by default; C split into finding checks and work-order proofs,
  with the check run before the quote is judged and a quote of a numbered criterion accepted; a blocking finding
  that quotes the product's code and a criterion is never made a note.
- Test that fails on the old code: a gating finding whose command fails on the product and whose quote is a
  criterion sentence becomes a note with the check not run.
- Expected effect: about 10 points fewer "with cuts" verdicts kept; 15% less active time kept; no real finding
  dropped unseen.
- Covers 23 (corrected); parks 5, 8, 24.

**11. Honest counting. Always on (scoring and tools only).**
- Evidence: `arms analyse` with no commit reads 958 runs; 19 failed runs with full marks and 14 runs that lost only
  capability tests are counted nowhere; 3 of 18 "silent" losses named the lost behaviour; a rig-fixed record still
  reads as a false acceptance; a failed medium run is scored on a workspace the user never receives; each medium
  hidden set has one page test.
- General fix: the arm tool reads only the queue's runs, in strata of family and version block, reports load-free
  time, and prints how many on-runs each switch acted in; the queue is balanced at every prefix; the ledger records
  each run's own switches; the scorer adds "failed with full marks", "capability lost under delivered", "loss
  named", a side record for a rig fix, and the delivered commit's score; hidden page tests for both medium rigs.
- Test that fails on the old code: ten runs outside the queue with a long second pass and ten queue runs split
  evenly; old code reports a difference.
- Expected effect: no score change. It is what makes items 1 to 10 measurable.
- Covers 17, 22, and the rig half of 19.

**12. End fixing that closes nothing. Behind a switch (efficiency; quality must hold).**
- Evidence: 353 of 826 fix rounds closed no defect; runs with ten or more fix stages: 41 of 42 at full hidden marks
  and 11 delivered clean; 3 sprints accepted at an escalation had no review at all and 2 of them lost a test
  (checked); 26 review fix passes were counted closed without a measurement (not re-checked).
- General fix: always on, small: the review after an accepted escalation never returns silently, and its fix pass
  is measured before "0 still open" is written. Behind a switch: a sprint's fixing ends after two rounds in a row
  that close no defect and change no check, with the open defects named; a step-sized reasoning budget for the
  one-file rewrite.
- Test that fails on the old code: an empty diff returns no review record; a scripted sprint of two rounds that
  change nothing opens a third.
- Expected effect: the long tail of run time down by up to a third; hidden score must hold within 5 points.
- Covers 6, 11, 18, 62, the second half of 58.

Build order: items 1, 2, 4, 5, 6, 9 and 11 are sure and go in one bundle. Items 3 and 7 start with their offline
replays, which need no live run. Items 8, 10 and 12 follow.

## 7. What to measure next

1. **One version, for real.** Deploy the bundle, then start the queue. `arms status` prints the version blocks. Any
   deploy ends the Measure run; the runs after it are a new one.
2. **Compare inside the period only.** The arm tool reads the queue's runs and nothing else (item 11), before the
   first run starts.
3. **Arms for the next queue:** LF.2338 on and off; "end fixing that closes nothing"; the blind expected values and
   the open-point check only if each passed its replay. D is built in, E is on, A and C are off and are not arms.
4. **Know what 300 runs can show.** At 150 runs an arm the week gives plus or minus 5 points on "every hidden test
   passed" and plus or minus 5 on silent loss. Verdict kinds, mutation score and minutes can be settled; a change of
   a few points in hidden score cannot. Honesty fixes are judged first on the stored workspaces (17 losing, about 50
   clean), then live.
5. **Time in load-free units:** output tokens and paced minutes from the cross-run profile, never active minutes.
   Hold the number of runs at once fixed for the whole run, or alternate it by whole days as its own test.
6. **Score what the user gets.** For a failed run score the delivered commit beside the workspace. Count "failed
   with full marks" and "capability lost under delivered" from the first run. Score in the sealed container.
7. **Medium lane:** four runs of each medium brief on the new version, with the hidden page tests in place first.
8. **Arm A:** not in the queue. About 40 pairs of change-request chains, built with it on and off, counting hidden
   regressions after the change.

## 8. Not verified by me

- The time report's transcript figures: lone pace, calls in flight, "65% of call time is load", the paced clock's
  shortfall. I checked only the budget stops and the arm tool's behaviour.
- The platform report's memory samples, the 53-minute backup window, and the cause of the pool that stopped growing
  (the report itself gives two candidate causes).
- The medium report's sorting of 20 red tests into suite faults, over-asking and real page defects.
- The per-run code readings in the honesty and stages reports, beyond the records I opened (fix journals,
  decisions, brief-reader files and stack records of all 317 runs; one finding-check file; one smoke file).
- That guestbook-app run-3511f6d1 scores 9/9 under the fixed rig. Every report treats it as a rig miss; nobody
  rescored it.
- Every "expected effect" above. Each is a count of this week's cases the fix is aimed at, not a measurement.
- Whether `docs/STATE.md`'s "default-allow release gate: not deployed" is still true (the stages report says it was
  live all week).
