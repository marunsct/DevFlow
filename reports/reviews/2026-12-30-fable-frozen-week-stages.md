# Fable review of the frozen week: stage design

Date: 2026-12-30 (JST). Angle: how each stage of the graph behaved from 12-23 08:55 to 12-30 JST, judged from
transcripts, workspaces and `.harness/` records. Read-only; nothing was run, scored or changed.

## 1. The answer in short

1. **The losses are decided before any code is written.** Of the 17 real small-brief losses (hidden or quality), 11
   were a rule the specification added or narrowed and the design review accepted; 4 were a wrong expected value in a
   locked test that a fixer then bent the product to; 1 was a fixer working around a locked test; 1 has no proven
   mechanism. The builder was the origin in none.
2. **The most dangerous single step is the candidate rewrite of a stuck acceptance defect.** In 28 of 283 released
   small runs a candidate rewrite turned a failing locked test green; 7 of those 28 lost a test (25%) against 11 of
   255 (4%) elsewhere. In four of them I read the code: the first, correct fix "still failed", and the candidate that
   was kept is the losing behaviour.
3. **The truth was in hand and dropped in at least 6 of the 17.** A builder's blocker, a brief-reader finding, a
   milestone review and a correct first fix each named the real cause; none of them is binding on what happens next.
4. **False alarms are mostly the harness's own.** 8 or 9 of the 14 are harness-caused (no suite locked, a pinned
   vulnerable dependency never handed to a fixer, the product's own log files, the replay's network), 4 or 5 are true
   but minor, 1 is rightly blocking.
5. **The medium lane is stopped by one rule.** 5 of 8 medium-2 runs ended at sprint 1 on the foundation rule; all 53
   hidden tests medium-2 lost are in those five. In the three I opened the failing locked tests were the suite's fault.
6. **Two plan items would make things worse as written** (items 1 and 56), and item 45 blames the dispute judge for
   losses it did not cause. Details in section 6.

What the gates that are "open" most of the time tell us: 252 of 283 runs locked their suite with review notes open
and 179 of 283 built from a specification the reviewer still wanted changed. Neither predicts a loss (6% against 6%,
7% against 5%). They are the normal state, so they carry no signal, and the few notes that matter are lost in them.

## 2. Method and limits

- Runs: 317 scored runs started from 12-22 23:55 UTC; 283 are released small-brief runs (a verdict was given), the
  base for every rate below. Outcomes from `data/bench/<run>.json`; a loss is a hidden or quality test lost that is
  not a rig miss (18 by the scorer; 17 after taking out guestbook run-3511f6d1, which is a rig miss, see 3.5).
- Per run I read `.harness/decisions.json`, `.harness/fix-journal.json`, `.harness/suite-against-the-brief.json`,
  `.harness/quarantined_unit_tests.json` and the transcript's stage and time fields for all 317 (scripted, read-only).
- Four helper passes traced 46 runs by hand (18 losses, 14 false alarms, 14 failed and medium runs). I re-opened
  the workspace myself for every claim marked **verified**; the rest is marked **helper** (read by a helper pass,
  not re-opened by me) or **unverified**.
- Stage minutes are wall time between transcript records, attributed to the later record's stage. In parallel mode
  stages overlap, so shares are approximate.
- One slip to clean up: a helper pass copied a script to `/tmp/digest.py` inside the `worker` container and could
  not remove it ("Operation not permitted"). It is inert. It should be deleted by the operator.
- I did not re-read the earlier Fable reviews in full; I checked what they led to through the code and the plan.

## 3. How each stage behaved

### 3.1 Intake: it finds the open questions, then answers them with nothing

- The intake asks at most five questions "whose answer would change what the product does". Over the 283 runs it
  recorded 1,302 such decisions; 1,122 (86%) are answered "as the brief states it, nothing added"
  (`src/app/agents/assumptions.py` `ASKING_RULE`).
- That answer gives the architect no direction. The architect then chooses, and chose the stricter or more inventive
  reading each time I looked:
  - signups-api: all three losing runs asked whether a person who cancelled may sign up again (run-b9a00b19 DR-2,
    run-c5abc73e DR-3, run-f2082d2a DR-3). The specifications answered with a refusal; the hidden test wants the
    person at the back of the line. **Verified** (decisions).
  - splitbill-cli: run-3759a0a2 and run-c44df2ba asked how a balance between cents is rounded; "nothing added".
    The specification added a rule of its own (below).
- Nothing downstream treats such a question as unsettled, except the one special case of a required value
  (`REQUIRED_STAYS_REQUIRED`, LF.2296).

### 3.2 Specification and design review: the brief's plain reading is replaced and the review endorses it

Eleven of the 17 losses start here.

| Run | What the specification added or narrowed | What the design review said |
|---|---|---|
| splitbill run-ee2b367a, run-0a803729, run-10d7a6cb, run-3759a0a2 | "first `remainder` sharers get `base + 1` ... shares always sum exactly" (the brief: "each balance rounded to cents") | "a design choice on a subject the brief does not address"; in run-3759a0a2 a major finding forced 667 down to 666 to keep the added rule |
| signups run-f2082d2a, run-c5abc73e | a cancelled person may not sign up again | "follows the brief's plain words" (helper) |
| openhours run-775b3d67 | sessions as full datetimes in one week of 2024 | asked for exactly that form; recorded "about the document" (helper) |
| league run-a98048eb | `GET /teams` as bare names, where the brief's own `POST` answers `{"name"}` | not raised (helper) |
| csvsum run-a5169fee | "binary content that `csv.reader` accepts is NOT refused" (the brief: a file that can't be read as CSV is an error) | "the brief names no content rule, so this is accepted" (helper) |
| wordstats run-ef74e429 | a word pattern that excludes the apostrophe, beside the example `it's` as one word | not raised (helper) |
| falcon run-ef55604e | start with `gunicorn` by bare name | not raised |

- The splitbill rule is **verified** in all four specifications (`docs/technical_specification.md` lines 68, 25, 24
  and 140 of the four workspaces, in the table's order). The model writes it every time: 4 of 4 runs that reached this point.
- `BRIEF_OVER_SPEC_ADDITIONS`, `ASSUMPTIONS_GATE` and `INTAKE_ASKS_FIRST` were on in every one of these runs. They
  are prompt rules. They did not stop it. The 12-22 plateau review found the same class (about 15 of 22 losses); the
  arms built since (A, C, D, E) show no change in hidden results (`loop.sh arms analyse`: -1, +1, -2, +2 points, every
  interval spanning zero).
- **The design reviewer can write a wrong number into the contract.** In run-c44df2ba the review rightly found five
  wrong worked examples, and its own remediation gave "TC-AC-5 File B `anna -30 ben -30 cara 90`" (90 shared by two is
  45 each). The architect copied it to `technical_specification.md:138`, beside its own formula (`sharers.length`,
  line 170) and a unit case that says -4500. No check compared them. **Verified.**
- **A held finding is "resolved" when the check stops matching, not when the rule is gone.** In openhours
  run-83ccd3b7 the `bounds` check held "a search window (7) ... the brief never states" as product-breaking (DR-9).
  After one revision "the workflow's check `bounds` no longer finds it" (DR-11), yet the final specification still
  says "the search is bounded at 7 days" (line 65), "scan at most the 7 consecutive days" (line 73) and has "ADR-03 -
  The next-opening search is bounded at 7 days and returns None". The settle step's rulings were all rejected on
  quoting form (`.harness/specification_rulings.json`: `rulings: []`, three `rejected`). That builder happened to
  follow the corrected contract (capability 8/8). Plan item 61 is the run where the builder followed the stale
  sentence instead (item 61 itself not re-opened by me). **Verified** for run-83ccd3b7.
- The time: the architect and the design review take 18.6% of all stage minutes (24.3 and 5.5 minutes a run). The
  gate recorded "N gating finding(s) not held: about the document, not the product" 349 times.

### 3.3 Acceptance authoring, the lock and the brief reader

- Expected values are not "written from the brief", whatever the lock decision says. They are copied from the
  specification's test cases and the plan:
  - numerals run-a4312367: `("mMcMxCiV", 1994)` at `acceptance/test_ac2_reverse_conversion.py:26`. The string is
    2994. It came from the milestone plan. **Verified.**
  - splitbill run-c44df2ba: `assertSuccess(finished, ['anna -30', 'ben -30', 'cara 90'])` at
    `split/acceptance/cli.test.js:235`. **Verified.**
  - openhours run-775b3d67: 191 of 191 dates in the locked suite are in June 2024 (helper).
- **The brief reader (`SUITE_JUDGED_AGAINST_THE_BRIEF`, on) catches some of these and its catch is not binding.**
  - It was right in signups run-b9a00b19: "test_ac9_all_state_survives_a_restart asserts ... a result the brief never
    gives", four lines, in `.harness/suite-against-the-brief.json`. The suite was locked with them open, and the
    product was later bent to that test. **Verified.**
  - It was right in splitbill run-ee2b367a (the -30 test; a dispute later repaired it).
  - It missed numerals (`lines: []`) and the -30 of run-c44df2ba. It reads the test with its expected value in view.
  - Across the week 7 runs ended with such an "asserted result" finding on file; 3 of them lost a test (43%) against
    15 of 274 (5%). Seven is few, but the direction is clear.
- **Two tests that create the same value were not seen.** In league run-ba72efef `teams.spec.js` lines 16 and 85 both
  POST `Red Lions ${SUFFIX}` and both expect 201. `SUFFIX` is a constant made once when the file loads
  (`'TM-' + Date.now() + ...`), not a new value at each use, so the second create must clash on any product that
  refuses a taken name. `tests_that_make_what_other_tests_make` did not name it. **Verified** (the test file); why the
  check stayed silent is unverified (the likely cause: a clock value is treated as new on every use even when it is
  stored in a file-level constant).
- Locking with notes open is the normal state (252 of 283, 89%) and predicts nothing (16 of 252 lost, 6%; 2 of 31
  lost, 6%). Median active time is 150 minutes with notes against 87 without, but that is confounded by family.
- Acceptance authoring and review take 20.4% of stage minutes (23.0 and 10.0 minutes a run).

### 3.4 Strengthening before the lock (arm A)

- 18.4 minutes a run in the 133 runs that had it (5.4% of all stage minutes). Mutation score +0.13, hidden results
  -1 point (-7 to +5), second-pass minutes +15.7 (`loop.sh arms analyse`).
- It cannot help the losses of this week: it measures whether tests notice a change to the code, not whether the
  expected values are right. In run-10d7a6cb it strengthened a suite that already held the wrong rounding (helper).
- Verdict: no hidden-test value shown. Keep it off by default until a week shows otherwise; do not spend more on
  plan items 5, 8 and 24 first.

### 3.5 Disputes and reclassification

- The judge ruled 62 times in the small runs: 56 times "no locked test called wrong". The mechanical checks sent
  tests for repair 173 times. So the mechanical path does almost all of the work.
- **Plan item 45 misreads several cases** (helper, with the files named in the helper's notes):
  - league run-a98048eb: the three rulings were correct; the loss is the specification's bare-name list.
  - reading-list run-864df16a: the test was repaired at the quoted line and re-locked (v2), not "reclassified
    whole". The loss is a fixer's workaround (3.6).
  - wordstats run-ef74e429: the judge was right; the locked test contradicted itself because the author copied the
    specification's pattern into the test's own helper.
  - splitbill run-ee2b367a: here the dispute did cost a test. The repair replaced the uneven fixture (10.005 three
    ways) with the brief's evenly dividing example, so the only locked guard on uneven rounding was removed.
- **The judge cannot see a helper at fault.** `suite.the_code_for_a_dispute` puts the files that hold the failing
  tests first, every other file after, and cuts at 16,000 characters. A helper file holds no test, so on a suite of
  several files it is cut off. In medium-2 run-53876745 `acceptance/support/session.js` `bearer()` returns the raw
  token (`return account.token;`) under a comment that says it is "the one place that adds the scheme". The product
  rightly requires `Bearer`. Seven tests across seven criteria were answered 401 at `POST /products`; the judge said
  "no locked test called wrong" three times (DR-15, DR-16, DR-18, six tests shown each time); fixers rewrote
  `src/auth.js` and three other files; the last fixer measured, found the product right, and blamed the harness's
  server. The run stopped with the product at 19/20 hidden after 505 active minutes. **Verified.**
- In the same run the harness's own foundation smoke had signed in and created a record successfully. Two
  measurements by the harness disagreed about one route and nothing compared them.
- `DISPUTE_SEES_EVERY_CAUSE` (off) widens the six-test window; it does not change which files are shown.
- Guestbook run-3511f6d1 (4/9) is a rig miss: the page's list sits in an `aria-live` region the rig read as an
  announcement (helper; a rig fix exists, the rescore is not re-verified).

### 3.6 Building and fixing

What 1,267 fix attempts in the 283 runs came to (`.harness/fix-journal.json`):

| Outcome | Count | Share |
|---|---|---|
| fixed, measured | 518 | 41% |
| left open, its tests still fail | 358 | 28% |
| unverified ("nothing the harness measures shows it gone") | 159 | 13% |
| reverted for breaking the product's own unit tests | 90 | 7% |
| left open, nothing changed | 60 | 5% |
| moved forward | 33 | 3% |
| reverted for breaking a locked test | 28 | 2% |
| reverted, compiler or start | 16 | 1% |

- By kind of fixer: a one-call rewrite fixed 192 of 693 (28%); an agent fixer 256 of 422 (61%); a candidate rewrite
  70 of 92 (76%). Order confounds this (rewrites go first), so it is not a reason to drop rewrites, only to read the
  76% with care: that number is what makes candidates dangerous.
- **Pattern 1: the product is bent to a wrong locked test.** All four **verified** in the journals and the code:
  - numerals run-a4312367: the builder wrote "that string is M-M-C-M-X-C-I-V = 2994 ... the fix belongs to QA"
    (`docs/sprint_1_summary.md:68`). No dispute followed, because only a fix stage's blockers can raise one
    (`_blames_a_locked_test` is called from the fix path alone, `workflow.py:4289`, `nodes/fixes.py:672`). The first
    fix was reverted; "Candidate 1 of 3 rewrites; its tests pass" then added a case fold that drops the second of
    two adjacent same letters, so `MmXxIv` reads 1014. 7/8 hidden.
  - splitbill run-c44df2ba: the first rewrite followed the specification's formula and "still failed"; the candidate
    divided by `people.length` when the payer is outside the list. The unit test that held the brief then failed and
    was rewritten. 9/10 hidden.
  - league run-ba72efef: fix 9f04b5d (409 on any clash) was right and was journalled "left open: its tests still
    fail"; the candidate added `if (clash.name === name) { response.status(201)...` (`src/app.js:76-80`). 7/9 hidden.
  - signups run-b9a00b19: the candidate matched the AC-9 test; the unit test holding the brief was repaired to agree
    (plan item 15, confirmed).
- **Pattern 2: a fixer works around a locked test.** reading-list run-864df16a: filtered rows are kept in the page
  off screen (`left:-9999px`, `role="presentation"`) so the locked role-based count reads 0 while a visible-text
  count reads 1 (helper). dupes run-7e5d37c0: after a repair kept a `python -c` bootstrap in the locked AC-9 test,
  six fix rounds grew an argument-guessing rule in `dupes/cli.py`; the review after the escalation called it major
  twice, and its fix pass was put back because it broke a unit test a fixer had written to pin the wrong rule
  (helper; plan item 63 names the unit tests, the root is the locked test).
- **Pattern 3: the product's own unit tests veto a correct fix.** 90 of 139 reverts were for breaking unit tests.
  For defects raised by a harness probe it is 29 of 133 attempts (22%). In notes-api-js run-0a0f3084 the edge probe
  asked that a list sent as `body` be refused; the fix was reverted twice for breaking "POST /notes with a non-string
  body field stores "" and answers 201", a unit test that pins the behaviour being replaced; release then blocked on
  the same finding. A false alarm. **Verified.** `UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE` covers a locked test turning
  green, not a probe finding.
- **Pattern 4: work nothing measured.** 159 attempts ended "unverified"; 93 of them were on review findings. In
  web-todo run-37f9be71 (10/10, 6/6, 19 defects raised, 3 fixed, 22 left open) seven attempts ended unverified, four
  of them rewrites of the README, and all five reverts were for the product's own unit tests.
- A good pattern to keep: in notes-api-php run-e5ed0be4 one defect took eight attempts and was fixed by the agent
  fixer that "measured, not guessed: a probe app"; the criterion deferred at the escalation was lifted at release when
  its tests passed (LF.2241 works).

### 3.7 Reviews (code, security, milestone) and the finding filter

- The review named the real cause and it was lowered or dropped in three losses:
  - numerals run-a4312367: milestone [blocking], quoting the code line. Arm C made it a note: "its check quotes
    neither the brief nor the interface" (`.harness/finding-checks.jsonl`). The reviewer had quoted a numbered
    acceptance criterion; `findings_on_a_check.judged` accepts only the brief and the interface
    (`quoted_from(check.quote, [brief, *interface])`, line 269). **Verified.** Plan item 23 does not name arm C.
  - splitbill run-c44df2ba: the milestone review saw that the shipped arithmetic and the specification differ and
    filed it as "Suggestion / documentation", because the change was "an accepted earlier fix whose differences from
    the specification are not findings". **Verified** (`docs/milestone_review.md`).
  - falcon run-ef55604e: the reviewer named the PATH risk and rated it a suggestion itself (helper).
- Arm C costs 24 second-pass minutes and shows no gain; in the one run where it decided something, it removed the
  finding that named the lost test.

### 3.8 Fix rounds, re-planning and escalation

- **"Only the unit tests fail" is a warning, not a formality.** 28 runs had an escalation that accepted or deferred
  with "every acceptance test due passes and only the unit tests fail"; 5 of them lost a test (18%) against 13 of
  255 (5%). In league run-ba72efef the unit tests set aside included "a failing write leaves the previous file
  untouched" and the run lost the restart test. Plan item 56 proposes to accept such sprints as a rule. On this
  evidence that would add silent losses.
- **The review after an escalation can vanish.** Of 40 runs with a sprint accepted at an escalation, 3 have no
  review decision at all; 2 of those 3 lost a test. `review_and_fix` returns `None` without a record when the diff
  since the accepted snapshot is empty (`review_after_escalation.py:381`). In league run-ba72efef no review ran
  (no `code_review_after_escalation` decision; **verified**); that this branch is the cause is unverified.
- Its fix pass is "not reviewed again" and is still counted "0 still open" (26 decisions in 26 runs). In wordstats
  run-ef74e429 the pass rewrote `'` as `\x27`, which changes nothing (helper).
- The technical lead takes 11.8% of stage minutes (19.1 a run). Plan item 18 stands; I did not measure it further.

### 3.9 Release checks and the verdict

The 14 false alarms (helper pass, with my checks where marked):

| Cause | Runs | True of the product? |
|---|---|---|
| No acceptance suite was locked (`acceptance_author` hands straight to `scrum_master` when no criteria are read; **verified**, `acceptance_nodes.py:641-643`) | roombook run-4b7d8091, dupes run-c85562de | harness-caused |
| A shipped dependency with a known advisory (the Java pack's pin; never handed to a fixer) | notes-api-java run-4a1cf1a9, run-a0a86100, run-caac2f57, run-3cd9f29c | true, harness-caused |
| The product's own test logs read as a dependency on the harness's folder | roombook run-f49eeea1 | false |
| The replay's `npm install` cut off by the network | guestbook run-da21a6f8 (alone), reading-list run-00426fcf (with a true blocking finding) | false |
| Edge probe: a wrong-type value accepted and stored as "" | polls run-77672e72, bookmarks run-ba7247cb, notes-js run-0a0f3084 | true but minor; in bookmarks the run's own specification ordered it |
| Concurrent-write probe: 1 or 2 of 16 creates unanswered | falcon run-64b7f172, run-da1e8a7f | minor; no lost write reported |

- **The edge probe and the specification are two harness voices that disagree** (plan item 9, three more cases). In
  bookmarks run-ba7247cb the design gate held a finding and then *resolved* it in favour of "`tag` is never a
  refusal ... any other type is normalised to `""`" (`docs/architecture_review.md:15`, AC-17, AC-19); the release
  probe then blocked the run for exactly that. **Verified.** The rule the probe holds is known on day one; it should
  be settled at the design gate, where it costs one revision, not at release, where it cost 3 to 5 reverted fixes
  and the verdict.
- All eight Java runs of the week started on the vulnerable pin; four fixed it with a one-line override; three of
  the four blocked runs went escalation, review, release with no security review, so the advisory first appeared at
  release (helper). Items 51 and 56 name other causes for run-caac2f57 and run-3cd9f29c; fixing those would still
  leave "not deliverable".
- Time lost after the product first reached release: 137 minutes in roombook run-f49eeea1 (409 active in all), 53,
  13 and 11 in three others (helper).
- A false acceptance the release cannot see today: falcon run-ef55604e (0/9, "delivered"), a start line that runs a
  tool by bare name from the PATH. Plan item 65 is confirmed.
- `docs/STATE.md` says the default-allow verdict rule is "not deployed"; a helper pass found it live all week and
  all 14 blockers on its kept list. Unverified by me; worth a line in STATE either way.

### 3.10 The capability lane (medium briefs)

- **The foundation rule.** `foundation.later_work_needs` holds a deferral when a failing criterion owns a route later
  sprints call, "whatever the pass share" (LF.2112), even when the foundation smoke passed. On an accounts-first
  product every later sprint calls sign-in, so one failing sign-in test stops the run. Decisions: run-53876745 DR-17
  "AC-1 fails and owns POST /auth/register, POST /auth/login, which later sprints' work calls", then DR-19 stop;
  run-45bc3c9d DR-16 stop at 20 of 26 locked; run-cf2ff35c DR-17 stop at 22 of 23 locked. **Verified** (decisions).
- 5 of 8 medium-2 runs stopped at sprint 1 this way (two before LF.2376, on the false smoke that fix removed).
  Sprint 2 never started in any of them, and the order tests it would have built are 18 of the hidden tests lost.
- What failed in the three runs not stopped by that false smoke: a helper that forgot the auth scheme (3.5); a shared sign-up helper
  that re-registers a fixed name in a fresh process (plan item 50); a test that a refreshed token must differ from
  the first (two runs; the brief says only "a new access token"; whether a token issued in the same second is
  identical is unverified); strict-mode locator faults (three runs, one repaired per dispute round).
- The four medium-1 runs that reached 17/17 took 657 to 963 minutes and fixed 2 to 4 of 21 to 28 defects (helper):
  full marks, with most fix work spent on the suite's own faults.
- Not fixed and recurring: the round-trip probe's false 409 (plan item 29) in run-cf2ff35c and run-dbd6d8ac.
- Plan item 31 says "Built (LF.2373)"; that note belongs to item 30. Nothing is built for item 31.

### 3.11 Two clean fast runs, for contrast

- recipescale run-a1318483: 44 minutes, one test round, no defect. wordstats run-3e27077f: 37 minutes, no defect.
- Both passed through the same "open" gates as the losing runs: gating design findings "not held" (2 and 3), a suite
  locked with notes open, and wordstats built from a specification with two points still open.
- The difference is only that the specification's reading of the brief was right. The 23 runs with no fix attempt at
  all have no loss, no false alarm and a median of 82 minutes. Every stage after the specification confirms; none
  corrects. That is the design fact behind sections 3.2 to 3.6.

### 3.12 Where the time goes (283 released small runs, 45,400 stage minutes)

| Stage | Share | Minutes a run |
|---|---|---|
| Architect | 15.2% | 24.3 |
| Acceptance author | 14.2% | 23.0 |
| Technical lead | 11.8% | 19.1 |
| Defect fix and remediation | 12.3% | 21.5 |
| Acceptance review | 6.2% | 10.0 |
| Strengthening (arm A; 133 runs) | 5.4% | 18.4 |
| Testing specialist | 5.0% | 8.0 |
| Design review | 3.4% | 5.5 |
| Milestone, security and advice reviews | 6.4% | about 12 |
| Dispute, escalation, release | 2.6% | about 5 |

## 4. The pattern behind it

One model reads the brief once, at the specification. Its reading reaches the contract, the test cases, the locked
suite and the unit tests. Every later check compares the product with that reading, not with the brief:

- the fixer is rewarded when the locked test turns green;
- the unit tests must yield to the locked suite;
- a milestone finding that the code and the specification differ is "an accepted earlier fix";
- arm C drops a finding that does not quote the brief or the interface;
- the escalation accepts when "every acceptance test due passes".

The only voices that hold the brief directly are the brief reader at the lock, the builder who computes a value for
real, and a reviewer who reads the code against the brief. Each spoke this week. None is binding. The fixes below make
three of them binding at the point where they speak, and add one independent reading where none exists.

## 5. Proposals, with what already exists

Each is general: no stack, product, engine or run is named in it.

| # | Proposal | Already built? | Build, measure or drop |
|---|---|---|---|
| P1 | Judge a stuck locked test before bending the product to it | No. Disputes are due after a failed attempt, or on a fix stage's blame; candidates come first (`CANDIDATE_FIXES_WHEN_STUCK`, on) | Build now |
| P2 | Work the locked expected values out again without seeing them; make a confirmed brief contradiction binding at the lock | Partly: `SUITE_JUDGED_AGAINST_THE_BRIEF` (on) reads with the answer in view and is not binding; `BRIEF_ONLY_EXAMPLES_AT_RELEASE` (off) failed its replay gate | Offline replay first, then a switch |
| P3 | Carry each intake question answered "nothing added" as an open point the specification may not restrict or add a rule to; one targeted check a point | No. `BRIEF_OVER_SPEC_ADDITIONS` (on) is a prompt rule; `SPEC_BOUNDS_NOT_IN_THE_BRIEF` (on) covers three kinds of bound | Offline replay first, then a switch |
| P4 | Settle the edge probe's rule at the design gate; unit tests that pin replaced behaviour yield to a probe fix | No. `UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE` covers locked tests only | Build now |
| P5 | Foundation rule: route ownership holds a deferral only when the smoke failed or later tests fail at that route | No switch; `foundation.py` (LF.2112) | Build now |
| P6 | Show the judge the helpers the failing tests import; a harness probe that succeeds where the suite fails at one route makes the suite the suspect | No. `DISPUTE_SEES_EVERY_CAUSE` (off) widens the test window only | Build now |
| P7 | A sprint whose only failures are unit tests is settled test by test against the brief; the review after an escalation never returns silently and its fix pass is measured | Partly: `review_after_escalation.py`; item 56 proposes the opposite | Build the silent-return and the measurement now; measure the rest |
| P8 | Harness-caused release blocks: no criteria is never a silent hand-off; an advisory with a same-major fix is a defect before release; the harness-folder check reads sources only; a fetch failure inside an install is unmeasured | No (plan items 16, 39, 27, 31, 46) | Build now |
| P9 | Arm C accepts a quote of a numbered criterion; a blocking finding that quotes the code and a criterion is never made a note | No | Build before any decision on arm C |
| P10 | A held design finding is resolved only when no statement of the overruled rule is left in what the builders read | No (plan item 61 covers rulings) | Build now, small |
| P11 | A file-level constant used by two tests as a unique value, both expecting success, is named before the lock | Partly: `tests_that_make_what_other_tests_make` | Build now, small |
| P12 | A dispute repair may not swap a test's distinguishing input for one the product already passed | Partly: `repairs_that_dropped_checks` | Measure (`CONTESTED_TESTS_CONFIRMED` does not cover it) |

## 6. Plan items this evidence changes

- **Item 1** ("a review finding still open should block the lock"): 89% of runs lock with notes open and the rate of
  loss is the same with and without. As written it adds authoring rounds to nearly every run for no gain. Narrow it
  to a confirmed finding that an asserted result contradicts the brief (P2).
- **Item 56** ("accept a sprint whose only failures are unit tests"): such runs lose a test 18% of the time against
  5%. Do not build it as written (P7). The false alarms it cites were caused by the advisory, not by the unit tests.
- **Item 45**: the dispute judge was at fault in 1 of the cases it lists (the splitbill repair that weakened the
  test), not in league run-a98048eb, reading-list run-864df16a or wordstats run-ef74e429. "A ruling that quotes a
  repair applies it" was already what happened in the reading-list run.
- **Item 15**, second case: a review note did name the number; the design reviewer wrote it.
- **Item 23**: the numerals finding was lowered by arm C's quote rule, not by the severity filter.
- **Item 34**: the locked suite already counted the store before and after an unparseable body and passed; no code
  path empties the store on a parse error (helper). The proposed probe would probably not have caught it. Mechanism
  unverified; find it before building.
- **Item 49(a)**: AC-20 exists in that specification; the harness numbered 18 criteria from the brief, so the two
  numberings differ and AC-17 means opposite things in them. One numbering is the fix.
- **Items 58 and 63**: both are symptoms of a wrong locked test (the same name created twice; a `python -c`
  bootstrap kept by a repair).
- **Items 5, 8, 24** (arm A refinements): no hidden-test value shown for the arm; park them.

## 7. What to build first

1. **Judge the test before bending the product (P1).**
   - Evidence: 28 runs kept a candidate rewrite on an acceptance defect; 7 lost a test (25%) against 4% elsewhere.
     Four read in full (numerals run-a4312367, splitbill run-c44df2ba, league run-ba72efef, signups run-b9a00b19):
     four of the week's eight false acceptances.
   - Fix: before candidate rewrites are asked for a locked-test defect, hold the dispute when any of these is true: a
     builder's or fixer's blocker names the test (extend `_blames_a_locked_test` to the build stage's blockers); a
     brief-reader finding is open on it; an earlier fix that followed the specification still failed it; or keeping
     the candidate would newly fail a unit test in the same file's tests. The judge is shown those four things.
   - Test that fails on the old code: a state with a locked-test defect at its second failed attempt and a build
     summary whose blocker names that test; the old code calls `fix_by_candidates`, the new code routes to
     `acceptance_dispute`.
   - Effect: up to 4 of 17 losses and 4 of 8 false acceptances; about one judge call in a tenth of runs. The judge
     missed the signups case when asked, so pair it with item 2.

2. **Work the expected values out blind, and make the brief reader binding (P2).**
   - Evidence: the wrong values 1994, -30 and the AC-9 roster were each copied from the specification or the plan;
     the reader that sees the answer missed two of three; where it was right (signups) the suite was locked anyway.
     7 runs ended with such a finding on file, 3 lost.
   - Fix: at the lock, one call a test file is shown the brief and each test's inputs and steps with the literal
     expected values blanked, and fills them in; the harness compares literal by literal. A difference goes back to
     the author with both workings. A test still in disagreement, or carrying a confirmed "result the brief never
     gives" finding, is locked as contested: its failure goes to the dispute, never to a product fixer, and no
     product change is kept only because it turned that test green.
   - First step, no live run: replay it over the week's stored first locks (`.harness/acceptance-locks/v1`) with the
     hidden outcomes known, as arm B's gate did. Pass mark: it flags the three wrong values above and falsely flags
     fewer than one clean suite in ten.
   - Test that fails on the old code: a suite with a contradiction finding open at the lock and a failing test under
     it; the old code sends a product fixer.
   - Effect: up to 3 losses directly; it also gives item 1 a reliable trigger.

3. **The foundation rule and the judge's view on medium briefs (P5, P6).**
   - Evidence: 5 of 8 medium-2 runs stopped at sprint 1; all 53 hidden tests lost there; in run-53876745 one helper
     line cost 505 minutes at 19/20 hidden, with the helper outside the judge's 16,000 characters.
   - Fix: (a) a criterion's route ownership holds a deferral only when the foundation smoke did not pass, or later
     sprints' tests fail at that route; (b) the dispute's code window puts the files the failing tests import
     directly after the failing tests' own files; (c) when the harness's own probe of a route succeeds and locked
     tests are refused at that route, the defect goes to suite repair with both measurements.
   - Tests that fail on the old code: `later_work_needs` with a route owned, the smoke held and at least half the
     sprint's tests passing returns a reason (new: none); `the_code_for_a_dispute` on a suite over the limit omits an
     imported helper (new: includes it).
   - Effect: the capability lane reaches its second sprint; the 18 order tests become reachable. Measure on the next
     four medium-2 runs.

4. **One rule for wrong-type values, settled at the design gate (P4).**
   - Evidence: 3 of 14 false alarms; 29 of 133 probe-fix attempts reverted for unit tests that pin the old
     behaviour; bookmarks run-ba7247cb's gate resolved a finding in favour of the behaviour the release then blocked.
   - Fix: the design gate checks the specification against the same rule the edge probe holds (a statement that a
     wrong-type or unparseable value is accepted or normalised is a held finding, with the rule quoted); where the
     locked contract still accepts the value in so many words, the probe's finding is a note; and a fix for a probe
     finding is not reverted for breaking only unit tests that assert the replaced answer, which go to the tests-only
     fixer.
   - Tests that fail on the old code: a specification line "a non-string value is stored as empty, never refused"
     passes the gate; a probe fix that breaks one unit test pinning the old answer is reverted.
   - Effect: 3 false alarms and about 30 reverted fixes a week.

5. **Harness-caused release blocks (P8).**
   - Evidence: 9 of 14 false alarms (2 no suite, 4 advisory, 1 logs, 2 replay install).
   - Fix: number criteria from the specification's own when the brief and intake give none, else stop; read
     advisories after the scaffold and raise a same-major fix as a mechanical defect, and check pack pins in pack
     conformance; the harness-folder check reads sources, manifests and start lines; a fetch failure printed inside
     an install is unmeasured, not blocking.
   - Tests that fail on the old code: a prose brief with empty intake measures routes to `scrum_master` with no
     suite; a manifest resolving a release with a same-major fix raises no defect before release; a stray log naming
     the folder blocks; install output with a fetch error blocks.
   - Effect: false alarms from 14 toward 5 in a like week; 137 minutes saved in the worst run.

6. **Open points from the intake (P3).**
   - Evidence: 11 of 17 losses start in the specification; 86% of intake questions are answered "nothing added";
     the intake had asked the very question in all three signups losses and two splitbill ones.
   - Fix: each such question is an open point. The specification states its choice beside it; the choice may not add
     a refusal, a new rule or a change to a value the brief defines; one call a point is shown the question, the
     brief and the specification's statements on it and quotes any that do, the harness keeping only quotes found in
     the text; a quoted statement is a held finding. Adopted specialist advice on an open point is held to the same.
   - First step, no live run: replay over the week's stored specifications and decisions. Pass mark: it holds the
     re-sign-up refusal and the remainder rule and falsely holds fewer than one clean specification in ten.
   - Test that fails on the old code: a decision "may X again? nothing added" with a criterion "X again is refused"
     passes the gate.
   - Effect: up to 6 of 17 losses if the replay passes. Prompt-only rules have failed here twice; do not ship this
     without the replay.

7. **Unit-only failures and the review after an escalation (P7).**
   - Evidence: 28 runs, 18% lost against 5%; 3 accepted sprints with no review, 2 lost; 26 fix passes counted closed
     without a measurement.
   - Fix: `review_and_fix` records why when it cannot review and falls back to the diff since the first commit; its
     fix pass is followed by the failing tests and by the review's own check before "0 still open" is written; a
     unit test failing beside a green locked suite is judged against the brief with the locked test of the same
     behaviour before either is rewritten or set aside.
   - Tests that fail on the old code: an empty diff returns `None` with no record; a fix pass that changes nothing
     is counted closed.
   - Effect: closes the path of 2 losses; replaces item 56.

8. **Small, sure repairs (P9, P10, P11).**
   - Evidence: numerals run-a4312367 (arm C dropped the finding that named the lost test); openhours run-83ccd3b7
     (the overruled 7-day bound still in three places after "resolved"); league run-ba72efef (one constant, two
     creates, both expecting success).
   - Fix: arm C's quote sources include the numbered criteria, and a blocking finding that quotes the product's code
     and a criterion stays gating; a held design finding is resolved only when its quoted statement, and the same
     bound or rule elsewhere, is gone from the specification the builders read; a file-level constant used as the
     unique value of two creates that both expect success is named before the lock.
   - Tests that fail on the old code: a check quoting a criterion sentence is made a note; a specification with the
     bound reworded in one section and intact in two is "resolved"; the two-test file locks with nothing named.
   - Effect: one loss each in a like week, at little cost.

Not on the list, on purpose: arm A's refinements (no hidden-test value shown), a general "open notes block the lock"
rule (no signal), and accepting unit-only sprints (adds losses).
