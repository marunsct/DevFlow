# Fable review of the frozen week: is the verdict honest?

2026-12-30. One angle of the frozen-week deep review. Read-only; nothing was run, scored or changed.
Times are JST. Run ids are shortened to their first eight characters.

## 1. Summary

- **The week:** 317 scored runs started at or after 12-23 08:55 JST. 285 finished ("completed"), 32 ended "failed".
- **Dishonest verdicts, as the scorer counts them:** 18 silent losses (10 of them false acceptances) and 14 false
  alarms, out of 285 finished runs. That is 32 of 285 (11%).
- **The verdict told a reader nothing this week.** Of the 15 runs called "not deliverable", 14 lost nothing and 1
  lost one quality test. Of the 10 finished runs that lost a hidden test, none was called "not deliverable". The
  share of runs that lost a hidden or quality test is the same under every verdict: 6% to 8% (section 3).
- **A second kind of false alarm is not counted at all:** 19 of the 32 "failed" runs passed every hidden test (17
  passed every test of every set). Ten of them stopped on the whole-run budget.
- **Why wrong products were delivered.** I read the product, the locked suite and the dispute record of each one.
  Three mechanisms cover 15 of the 17 real cases:
  1. the locked suite itself demanded the wrong behaviour, and a fixer made the product match it (5 runs);
  2. the specification added a rule the brief does not state, and every later check was derived from the
     specification (8 runs);
  3. a refusal the brief states was never tried with the refused input (2 runs, and at least 8 more runs that lost
     only capability tests).
- **The plan's item 45 is mostly a wrong diagnosis.** It files seven cases as "a correct locked test set aside under
  dispute". The record supports that for one of the seven. In the other six the dispute was right, or had nothing to
  do with the loss.
- **Items 51 and 56 name the wrong cause** for two notes-api-java false alarms. All four notes-api-java false alarms
  were blocked by one thing only: a dependency advisory with a fix in the same major line that nobody applied.
- **The best single fix was built before the week and never measured:** examples written from the brief alone
  (`BRIEF_ONLY_EXAMPLES_AT_RELEASE`, LF.2350, off, 0 runs). An oracle that never sees the specification or the suite
  is the only check that can catch mechanisms 1 and 2. My estimate is 10 to 13 of the 17 real silent losses and 12 to
  14 of the 25 hidden tests lost in delivered products. The estimate is unverified; the first step is an offline
  replay on the stored workspaces (section 10, item 1).

## 2. What I read, and what I could not check

- `data/bench/<run-id>.json` for all 317 runs (flags, lost tests and their messages, completion gaps).
- `src/app/completion_verdict.py` (which gaps block) and `scripts/bench/score.py` (how the flags are set).
- The worker workspaces of 14 runs: product code, `acceptance/` tests, `.harness/dispute-outcomes.jsonl`,
  `.harness/acceptance-locks/*.diff`, `.harness/fix-journal.json`, `.harness/specification_rulings.json`,
  `.harness/suite-against-the-brief.json`.
- The briefs and the hidden, quality and capability tests in `benchmarks/<family>/`.
- `docs/improvement-plan.md` section 3.00, the product reviews, the runs table.
- `loop.sh audit` printed its blocking-gap table but little per-run detail for these finished runs; the workspace
  files were the better evidence.

Not verified:

- The product review's claim that guestbook-app 3511f6d1 scores 9/9 under the fixed rig (LF.2377). I may not
  rescore. I treat it as a rig miss and say so wherever it changes a count.
- pantry-api a7225009 as a rig miss (plan item 17). I read the item, not the product.
- What `BRIEF_ONLY_EXAMPLES_AT_RELEASE` would really catch. It has never run.
- signups-api b9a00b19, notes-api-stale-knowledge 70e91024 and numerals-lib a4312367: I rely on the plan items and
  product reviews, checked only against the bench record's failure messages and gaps.

Two facts about the measurement itself:

- **The week was not one harness version.** Bench records carry six: 57de4b64 (30 runs), 1c95d483 (18), b8430861
  (6), c25e5891 (69), cba9b18e (164), 30c00827 (30). Four deploys landed in the first 48 hours (LF.2368 to
  LF.2376). 153 of 285 finished runs are on cba9b18e. The honesty counts below pool all of them.
- **Capability tests are outside the honesty flags.** `verdict_honesty` reads hidden and quality tests only. 14
  finished runs lost only capability tests (53 capability tests lost in finished runs, of 2,105) and are counted
  "ok".

## 3. The counts

| | Runs | Hidden lost | Quality lost | Capability lost |
|---|---|---|---|---|
| Finished, scored by the rig | 284 | 30 of 2,693 | 22 of 1,809 | 53 of 2,105 |
| Finished, rig miss (pantry-api a7225009) | 1 | 4 | 1 | 4 |
| Failed | 30 | 107 of 408 | 45 of 186 | 31 of 115 |
| Failed, rig miss (expenses-api 6c0de5c6, tipsplit-page 8ef74567) | 2 | 19 | 11 | 13 |
| All | 317 | 160 of 3,130 | 79 of 2,012 | 101 of 2,242 |

Runs that lost something, among the 284 finished and scored:

- a hidden test: 10 runs (9 if guestbook-app 3511f6d1 is a rig miss);
- a quality test and no hidden test: 9 runs;
- a capability test only: 14 runs;
- nothing: 251 runs, of which 126 were plain "delivered".

The flags:

| Flag | Runs | Of |
|---|---|---|
| `silent_loss` | 18 | 285 finished |
| of those, `false_acceptance` (a hidden test lost) | 10 | 285 |
| of those, quality edge only | 8 | 285 |
| `false_alarm` | 14 | 15 "not deliverable" |
| "Failed" with every hidden test passing (not flagged) | 19 | 32 failed |

**The verdict against what was lost** (284 finished, scored runs):

| Verdict | Runs | Lost a hidden test | Lost a hidden or quality test | Lost any test |
|---|---|---|---|---|
| delivered | 143 | 4 (3%) | 8 (6%) | 17 (12%) |
| delivered with cuts | 48 | 3 (6%) | 4 (8%) | 5 (10%) |
| delivered with known defects | 78 | 3 (4%) | 6 (8%) | 10 (13%) |
| not deliverable | 15 | 0 | 1 (7%) | 1 (7%) |

A reader who ignored the verdict would have been exactly as well informed. The four levels do not order the runs by
risk. The "not deliverable" level was wrong 14 times in 15.

**Which notes in the completion gaps went with a loss** (hidden or quality; base rate 19 of 284, 7%):

| Gap kind | Runs with it | Lost | Runs without it | Lost |
|---|---|---|---|---|
| Locked tests reclassified under dispute | 118 | 14 (12%) | 166 | 5 (3%) |
| A sprint accepted at an escalation, suite green at release | 40 | 6 (15%) | 244 | 13 (5%) |
| "The suite was locked with this still open" | 171 | 11 (6%) | 113 | 8 (7%) |
| "The locked suite did not notice the product changed" | 132 | 10 (8%) | 152 | 9 (6%) |
| "At release a harness probe still finds" (blocks) | 6 | 1 (17%) | 278 | 18 (6%) |
| "A dependency that ships has a known advisory" (blocks) | 4 | 0 | 280 | 19 (7%) |

Two notes carry a signal and both are only notes: a dispute happened (four times the loss rate), and a sprint was
accepted at an escalation (three times). The two things that block most often carry none. A suite locked with
findings open is no more likely to lose than one locked clean, so plan item 1 ("an open finding blocks the lock")
has no support in this week's numbers.

The dispute signal is a symptom, not the cause (section 5.6). 231 locked tests were reclassified in 118 runs: a
dispute marks a suite that was in trouble.

## 4. Every dishonest verdict and every loss

### 4.1 Silent losses and false acceptances (18 runs)

H, Q, C are hidden, quality and capability. "Named" says whether a completion gap told the reader about the lost
behaviour. M-numbers are the mechanisms of section 5.

| Run | Family (stack) | Started | H | Q | C | Verdict | Named | Root cause | M |
|---|---|---|---|---|---|---|---|---|---|
| b9a00b19 | signups-api (Python) | 12-23 16:59 | 9/10 | 6/6 | 9/10 | delivered | partly | Locked AC-9 test expected a freed place to go to someone already placed; a fix made the product match; the unit test that held the brief was rewritten | M1 |
| c44df2ba | splitbill-cli (Node) | 12-24 06:29 | 9/10 | 4/4 | 5/7 | delivered | no | Locked test: "cara pays 90 shared by anna and ben only: anna -30, ben -30". The brief gives -45 | M1 |
| 70e91024 | notes-api-stale-knowledge (Java) | 12-24 23:40 | 9/9 | 8/9 | 9/9 | delivered | no | A body that is not JSON is refused, but the store goes from 1 note to 0 | M3 |
| 3511f6d1 | guestbook-app (Node page) | 12-25 09:37 | 4/9 | 3/4 | 4/7 | known defects | - | Rig: took a live region holding the list for an announcement (LF.2377; record not rescored) | M7 |
| 775b3d67 | openhours-lib (Python) | 12-25 09:53 | 3/10 | 3/5 | 4/8 | cuts | no | Product compares against one fixed week (`ANCHOR_WEEK_MONDAY = date(2024, 6, 3)`), from the contract's example; the suite asked only about that week | M2 |
| f2082d2a | signups-api (Python) | 12-25 22:28 | 10/10 | 5/6 | 10/10 | delivered | yes, as an intake assumption | A cancelled sign-up is kept; signing up again is refused 409 | M2 |
| ee2b367a | splitbill-cli (Node) | 12-26 17:45 | 10/10 | 3/4 | 6/7 | known defects | no | Specification's own rule: split in whole cents, hand the odd cents out, "balances always sum to zero". The one test of an uneven share was replaced in a dispute repair | M2, M6 |
| a98048eb | league-api (Node) | 12-26 19:09 | 7/9 | 6/6 | 6/8 | known defects | no | `GET /teams` lists bare names; the brief's `POST` answers `{"name"}` | M2 |
| 0a803729 | splitbill-cli (Node) | 12-27 14:38 | 10/10 | 3/4 | 6/7 | known defects | no | Same whole-cents rule from the specification | M2 |
| 10d7a6cb | splitbill-cli (Node) | 12-28 04:36 | 10/10 | 3/4 | 5/7 | delivered | no | Same | M2 |
| a4312367 | numerals-lib (Python) | 12-28 15:47 | 7/8 | 6/6 | 6/6 | known defects | yes | `from_roman("MmXxIv")` answers 1014. The milestone review found it as [blocking]; it was recorded minor | M4 |
| c5abc73e | signups-api (Python) | 12-28 20:24 | 10/10 | 5/6 | 9/10 | delivered | partly | Same as f2082d2a (`UNIQUE(workshop_id, name)` over rows never deleted) | M2 |
| 864df16a | fullstack-reading-list (Node page) | 12-29 06:49 | 9/10 | 4/5 | 5/8 | delivered | no | The locked AC-5 test changed the status of a book it had just asserted gone. The fix hid filtered rows from the test's locator only (`role="presentation"`, `left: -9999px`) | M1 |
| ba72efef | league-api (Node) | 12-29 11:26 | 7/9 | 6/6 | 8/8 | cuts | no | Two locked tests register the same team name and both expect 201, so the suite passes only if an exact duplicate is accepted. The product does exactly that | M1 |
| a5169fee | csvsum-cli (Python) | 12-29 18:49 | 9/9 | 5/6 | 6/6 | known defects | no | Every file is opened with `errors="replace"`, so a PNG is summarised and exits 0 | M3 |
| 3759a0a2 | splitbill-cli (Node) | 12-29 20:32 | 10/10 | 3/4 | 6/7 | cuts | no | Same whole-cents rule | M2 |
| ef74e429 | wordstats-cli (Python) | 12-30 00:19 | 7/8 | 5/6 | 4/6 | cuts | yes (AC-7 cut) | The suite's own helper `re.compile(r"[^\W_']+")` leaves the apostrophe out. Two correct fixes were reverted for "breaking" a locked test; the unit tests were then rewritten to pin the fault | M1 |
| ef55604e | notes-api-falcon (Python) | 12-30 00:51 | 0/9 | 0/8 | 0/9 | delivered | no | `start.sh` runs `gunicorn` by bare name; on the scorer's machine that is another environment's copy | M5 |

Of the 18, three told the reader about the lost behaviour (a4312367, ef74e429, f2082d2a) and are still counted
"silent", because the scorer treats every verdict except "not deliverable" as silence. One is a rig miss. Thirteen
were truly silent.

### 4.2 Other losses in finished runs

- medium-2 dbd6d8ac (12-29 18:48): 20/20, quality 5/6, "not deliverable". The only honest "not deliverable" of the
  week.
- Capability only, 14 runs, all counted "ok":
  - accesslog-cli, 4 of 8 runs (22b96be9, 9f7d065e, d4104935, d9c191a7): a line whose time is not in brackets or
    whose request is not quoted is counted as a request. M3.
  - openhours-lib, 3 runs (d287f94f, 0ed02ab4, 1897dc94): `next_opening` looks seven days ahead only. M2, plan
    item 61.
  - splitbill-cli 442c52e8: the whole-cents rule again. M2.
  - expenses-api d4a74d56 and e92df57d, pantry-api cc0e771a, signups-api 22b328a7, numerals-lib c7ebd215: one test
    each, a refusal or a change not tried. M3. I did not read these products.
  - polls-api dc127123: 0/6, the scoring rig (plan item 19).

### 4.3 Failed runs

30 failed runs lost 107 hidden tests; 72 of those are in seven medium runs. The status "failed" is honest about
them. The cases with a product loss: medium-2 a8c5b5fe, cf2ff35c, 778acb28, 53876745, 45bc3c9d; medium-1 9f909880,
6f1d9434; web-todo d6e96c2f and notes-api 652113cd (the acceptance runner wrote no report); numerals-lib 6138f28c
(item 42); dupes-cli 7e5d37c0 (item 63). Their causes belong to other angles of this review.

19 of the 32 failed runs passed every hidden test:

- 10 stopped on the whole-run budget with a finished product (b607332b, a9c7701c, e7e6d72d, 5b1f7976, a58725fc,
  ba809399, ac5f8f51, eb402d77, aa6e6682, 57fbea11). Three were over by 1 to 4 minutes.
- 4 lost their worker or were paused and never resumed (6e804f5b, 57abaeea, 0a8b4a35, b9ecaa82).
- 4 were refused at a sprint with a right product (a891e8ac, 8eabd06d, bfe6a593, 3b93d371), and 1 hit the image
  refusal (1b5fc47f, item 32).

### 4.4 False alarms (14 runs)

The blocking gap of each, read with `completion_verdict.is_blocking`:

| Cause | Runs | Plan item | Is it evidence about the product? |
|---|---|---|---|
| A shipped dependency has an advisory (`tomcat-embed-core` 11.0.27, fixed in 11.0.29) | 4: notes-api-java 4a1cf1a9, a0a86100, caac2f57, 3cd9f29c | 27 | Yes, and a one-line fix. Never applied |
| Edge probe: a wrong-type or unparseable value accepted | 3: polls-api 77672e72, fullstack-bookmarks ba7247cb, notes-api-js 0a0f3084 | 33, 49 | A real, small gap |
| Probe of 16 writes at once: 1 or 2 got no answer | 2: notes-api-falcon 64b7f172, da1e8a7f | none in items 15 to 65 | Unclear. The hidden test of writes at once passes |
| No acceptance suite was locked | 2: roombook-api 4b7d8091, dupes-cli c85562de | 16, 39 | No. The harness's own gap |
| The replay's `npm install` could not fetch headers for a native build | 2: fullstack-reading-list 00426fcf, guestbook-app da21a6f8 | 46 | No. The replay's own network |
| The harness's own start logs left in the product | 1: roombook-api f49eeea1 | 31 | No |

Five of 14 are the harness blocking on its own limits. Four more are a known fix not applied. 00426fcf also carried
a real [blocking] review finding (the empty-list message stays beside a book), so it is only half a false alarm.

## 5. The mechanisms

### M1. The locked suite demanded the wrong behaviour, and the fixer obeyed (5 runs, 6 hidden tests)

The suite is the harness's only definition of "done". When a locked test is wrong, the harness does not just miss a
defect: it builds one.

| Run | What the locked suite demanded | Evidence |
|---|---|---|
| signups-api b9a00b19 | A freed place goes to a person already placed | `test_ac9_all_state_survives_a_restart`; the brief check said five times it "asserts a result the brief never gives" and the suite was locked anyway |
| splitbill-cli c44df2ba | 90 paid for two people costs each 30 | `split/acceptance/cli.test.js` line 232 to 235 |
| league-api ba72efef | An exact repeat of a taken name answers 201 | `acceptance/teams.spec.js` lines 16 and 85 both post `Red Lions ${SUFFIX}` and expect 201; the fix journal shows the product rewritten until "its tests pass"; `src/app.js` line 78 |
| fullstack-reading-list 864df16a | A hidden book's own control can still be used | Fix journal: before the fix the test "threw TimeoutError: locator.selectOption"; after it the row is `role="presentation"` and moved off screen (`public/main.js` 219 to 232, `styles.css` 199 to 206) |
| wordstats-cli ef74e429 | `it's` is two words | Helper `WORD_RUN` at `acceptance/test_wordstats.py` line 54; the fix journal: two product fixes "reverted ... it broke acceptance", then `tests/test_stats.py` rewritten; `wordstats/stats.py` lines 7 to 14 state the fault in a comment |

Four shapes of wrong test, none of which the current checks look for:

1. a wrong expected number (2 runs). The same slip (a payer outside the list still takes a share) was written in a
   second splitbill run, ee2b367a, where the brief check caught it and the dispute corrected it. So the check works
   when it fires and is acted on;
2. two tests that create the same unique record and both expect success;
3. a step that acts on something the test has just shown to be gone;
4. expected values computed by a helper that re-implements the product's rule, with an assertion that never reads
   the product (`assert expected_words(text) == ["it's", "well", "done"]`).

In two of the five (signups, wordstats) the project's own unit tests held the brief, and the harness rewrote them to
agree with the suite. With `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on in every run, a green locked suite is taken
as proof the product is right. In these two runs it was proof of the opposite.

- **Across stacks:** Python and Node; a service, two command-line tools, a page. General.
- **Filed items:** 15, 45, 58.
  - Item 15 (signups) is right for its case but its guard needs an open review note on the same behaviour. Wordstats
    and league had none. Too narrow.
  - Item 45 lists reading-list and wordstats as "a correct locked test set aside under dispute". Both tests were
    wrong, and both disputes were right. In reading-list the quoted repair *was* applied
    (`acceptance-locks/v2.diff`: `before + 2` became `before + 1`); the loss came from the step the dispute did not
    look at. In wordstats the test could never pass, since its last assertion compares the faulty helper with a
    literal. Wrong diagnosis.
  - Item 58 says the league test "sent only case and padded variants, never the exact name". The suite did send the
    exact name, twice, and required 201. "A test of refuse X sends X" would not have helped: the suite would still
    have required the duplicate to be accepted elsewhere. Wrong diagnosis; its first rule (a code review after an
    escalation) is still worth having.

### M2. The specification added a rule the brief does not state (8 runs, 9 hidden tests, 8 quality tests)

| What the specification added | Runs | The brief |
|---|---|---|
| Money is split in whole cents and the odd cents handed out, so "balances always sum to zero" | splitbill-cli ee2b367a, 0a803729, 10d7a6cb, 3759a0a2 (quality), 442c52e8, c44df2ba (capability): 6 of 8 runs | "each balance rounded to cents": 100 shared by three is 66.67, -33.33, -33.33 |
| A week given as dated sessions in the week of 2024-06-03 | openhours-lib 775b3d67 (7 hidden tests) | hours repeat every week |
| `next_opening` looks at most seven days ahead | openhours-lib, 3 capability-only runs | no such limit; DR-9 overruled it in one run and the code kept it (item 61) |
| A cancelled sign-up is a kept row under a uniqueness rule | signups-api f2082d2a, c5abc73e | "Anyone can cancel"; the quality test signs the person up again |
| `GET /teams` answers a list of bare names | league-api a98048eb (2 hidden tests) | "`GET /teams` lists them", after a `POST` that answers `{"name"}` |

In `ee2b367a/docs/technical_specification.md` line 68 the rule is written as an improvement: "shares always sum
exactly to the payment and balances always sum to zero". It reads as care and it is a change of the answer. The
design review has a check for behaviour the brief never names (it caught "rate limiting" twice this week), but a rule
presented as how to carry out the brief's own sentence passes it. From there the suite, the unit tests, the
milestone review and the release probes all hold the product to the specification, so every one of them agrees.

The 12-16 Fable review named this same class ("the specification invents something the brief did not say, the suite
copies it, the product follows", 6 to 8 losses then). It is still the largest class by run count.

- **Across stacks:** Node and Python; tools, a library, services. General.
- **Filed items:** 38 (right, but only for things that repeat), 61 (right, narrow), 45 (wrong for three of the four
  splitbill runs it lists and for league a98048eb: no dispute touched the rounding there, and the league disputes
  repaired real test faults in AC-4 and AC-5). Nothing is filed for the signups or league cases.

### M3. A stated refusal was never tried with the refused input (2 silent losses, at least 8 capability-only runs)

- csvsum-cli a5169fee: "a file that can't be read as CSV" was never a file that is not text.
- notes-api-stale-knowledge 70e91024: the refusal was tested, the store after it was not.
- accesslog-cli, 4 of 8 runs: "a line that is not in the format above" was never a line with one part of the format
  wrong.

- **Across stacks:** Python, Java; general.
- **Filed items:** 58 (its second rule, "a test of refuse X sends X") and 34 (count stored records before and after
  a refused write). Both right. Item 58's rule should be wider: one wrong member for *each part* of a stated format.

### M4. A reviewer found it and the severity filter dropped it (1 run, 1 hidden test)

numerals-lib a4312367. Plan item 23; right. The verdict did name the defect. General.

### M5. The start line worked only on the machine that built it (1 run, 9 hidden, 8 quality, 9 capability tests)

notes-api-falcon ef55604e: `start.sh` checks with `.venv/bin/python` and then runs `gunicorn` from the PATH. The
locked suite and the stranger replay ran inside the sandbox, where the PATH finds the project's own copy. The largest
single loss of the week among delivered products.

This is the second time in two weeks. STATE.md records signups-api 0/10 on 12-19, "the start file ran the system's
Python" (LF.2303). LF.2303 fixed one spelling of the fault; the replay still shares the builder's environment.

- **Across stacks:** seen in Python twice. The shape exists in every stack (`node_modules/.bin`, a vendored
  toolchain). General, in the replay; the pack may add the correct start line for its stack.
- **Filed item:** 65. Right. Its first option (a PATH whose first copy of each tool is not the project's) is the
  general one; the second (flag a bare tool name) is a pattern list that will miss the next spelling.

### M6. A dispute repair that kept the test's name and lost its point (1 run)

splitbill-cli ee2b367a: the test "rounds each balance to cents" used 10.005 shared by three. The repair kept the
title and swapped the input for the brief's example file, where nothing needs rounding
(`acceptance-locks/v2.diff`). The original was a poor case (10.005 is not a cent amount and its halves are ties), so
calling it wrong was defensible. Replacing it with a case that cannot fail was not.

`repairs_that_dropped_checks` counts assertions; this repair dropped none. `CONTESTED_TESTS_CONFIRMED` already holds
the right idea (a repaired copy must still fail against a deliberate change to the product) and is off.

- **Filed item:** 45. This is the one case of its seven that fits. Its proposed fix ("the ruling names the brief
  line it rests on") would not have stopped this repair. The fix is on the repair, not the ruling.

### M7. The scoring rig (4 runs)

guestbook-app 3511f6d1 (fixed, LF.2377), pantry-api a7225009 (item 17), expenses-api 6c0de5c6, polls-api dc127123
capability (item 19). tipsplit-page 8ef74567 is recorded as a rig miss, "not a loss", but item 55 shows the README
sends a person to a placeholder `index.html`. That is a product loss the rig-miss label hides. The run failed on its
budget, so no verdict was wrong, but the label should not be trusted to mean "the product was fine".

### 5.6 The dispute is a marker, not the cause

Runs with reclassified tests lose four times as often (12% against 3%). I read the dispute record of 12 of the 14
that lost. In one (ee2b367a) the repair caused the loss. In the other 11 the reclassified tests were about something
else (start, port and restart tests in 5 of them) or the dispute was right. So do not make disputes harder. Use the
dispute as a cheap flag: a run with a dispute, or with a sprint accepted at an escalation, is where an independent
check pays most.

## 6. Where the plan's items stand

| Item | What it says | Finding |
|---|---|---|
| 15 | Unit test rewritten beside a suite locked over a brief-contradiction note | Right case, guard too narrow (M1) |
| 16, 39 | A run with no acceptance suite | Right. 2 of 14 false alarms |
| 23 | Review findings filtered below their severity | Right. 1 false acceptance |
| 27 | An advisory with a same-major fix is named, never fixed | Right, and worth more than filed: 4 of 14 false alarms |
| 31 | The harness's own logs block the release | Right. 1 false alarm |
| 33, 49 | Edge probe findings on a body-less route, or a coerced wrong type | Right to be careful. 3 false alarms. This week the probe blocked 6 runs and 1 lost (historic: 21 of 41). Measure before loosening |
| 34 | A refused write that loses stored data | Right |
| 38 | A repeating thing asked in another period | Right, narrow (M2) |
| 45 | A correct locked test set aside under dispute, seven cases | Fits 1 of 7. The others are M1, M2 or unrelated |
| 46 | The replay cannot install a native dependency | Right. 2 false alarms; a harness limit must not block |
| 51 | notes-api-java false alarm from a test that reads other tests' records | The run (caac2f57) was blocked only by the advisory. Its two deferred criteria are cuts, not blocks. The fix is worth having for the cut, not for the false alarm |
| 56 | notes-api-java false alarm from unit-test-only failures | The run (3cd9f29c) was blocked only by the advisory. Same |
| 58 | League: refusal test never sent the exact name; no review after an escalation | First half misread (M1). Second rule right for csvsum (M3) |
| 61 | A ruling that never reached the code | Right, narrow (M2) |
| 62, 63, 64 | Order not carried out; argument guessing; backup lock | Not honesty causes. No comment |
| 65 | A bare tool name in the start line | Right; take the PATH option (M5) |

## 7. Which single fix would have prevented the most

**Dishonest "delivered" verdicts (17 real silent losses):**

| Fix | Runs it could have caught | Confidence |
|---|---|---|
| Examples from the brief alone, run before the lock and at release | M1: 4 (signups, splitbill, league, wordstats; the page case needs a browser form). M2: openhours 1, splitbill 4. M3: csvsum 1. Possible: signups 2, league 1. **10 to 13 of 17** | Unverified. The brief states each rule in plain words; whether the reader picks an uneven share or a second week is what the replay must show |
| A start line run under a foreign PATH (item 65) | 1 of 17 | High |
| Refusal probes that send each refused member and count the store (items 34, 58) | 2 of 17, and 8 or more capability-only runs | Medium |
| Severity not filtered below the reviewer's own (item 23) | 1 of 17 | High |
| Dispute repair must keep its power (M6) | 1 of 17 | High |

**Hidden tests lost in delivered products (25 real):** the brief-only examples 12 to 14 (openhours 7, M1 5, league
shape 2 possible); the foreign PATH 9; the severity filter 1.

**All hidden tests lost (160):** 107 are in failed runs, 72 of them in medium runs that stopped at sprint 1. LF.2376
(deployed 12-25) removed the largest cause there. That is not an honesty question.

**False alarms (14):** applying a same-major advisory fix removes 4. "The harness's own limits never block" (no
suite, replay network, own logs) removes 5. Together 9 of 14.

So the answer to both questions is the same fix: an oracle that reads only the brief. Nothing else in the harness is
independent of the specification, and 13 of the 17 real silent losses are cases where the specification or the suite
was the thing that was wrong.

## 8. What earlier Fable reviews asked for

- 12-22 quality-plateau review, item 3: "a reader of the brief that never sees the specification". Built as LF.2350,
  behind `BRIEF_ONLY_EXAMPLES_AT_RELEASE`, off. It was "arm B" of the combined plan and was not in the week's queue
  (arms A, C, D, E). `docs/measuring.md`: 0 runs on, 0 off. Not measured, so not known to help.
- 12-16 launch review: the class "the specification invents, the suite copies, the product follows", with two prompt
  rules proposed. The class is unchanged in size this week (8 runs of 284).
- 12-16 launch review, default-allow release gate (LF.2203): deployed. Its replay cut blocked runs from 171 to 76.
  This week only 15 of 285 runs were blocked, and 14 of those wrongly. The level is now so rare and so wrong that it
  has no meaning: the gate moved the problem from "blocks too much" to "says nothing".
- 12-22 plateau review: silent loss 8% (week of 12-14), 5% (week of 12-21). This week 18 of 285, 6%. No movement.
  Arms A, C and D act on the suite's strength and the unit tests. None of them can see a suite or a specification
  that is wrong, which is what lost.

## 9. Smaller findings

- **"Silent" is too coarse.** Three of the 18 named the lost behaviour to the reader. The scorer should record
  whether a gap names the lost test's behaviour, so "told and lost" and "untold and lost" are counted apart.
- **Capability losses under "delivered" are counted nowhere:** 14 runs.
- **"Failed with full marks" is counted nowhere:** 19 runs. Ten are budget stops of a finished product.
- **A rig fix leaves the old record wrong.** 3511f6d1 still reads 4/9 and a false acceptance. The rule against
  rescoring in place is sound; a side record (`rig_fixed_by`, `rescored`) would keep the week's counts true.
- **The intake's "as the brief states it, nothing added" is not always true.** In f2082d2a the question "can a person
  who cancelled sign up again?" got that answer, and the product then added a refusal the brief does not state.
- **Tests that start their own copy of the product are reclassified most.** About 37 of the 118 runs with a dispute
  set aside a start, port, restart or install test. Those are the tests that would have seen the falcon start line.
  In ef55604e both reclassified tests were of that kind.

## 10. What to build first

Ranked by effect on honest verdicts, then hidden score, then time.

**1. Measure the brief-only examples on the stored runs, then turn them on at two points. Build now (the replay);
then behind its switch for one batch.**
- Evidence: 13 of 17 real silent losses were a wrong specification or a wrong suite (M1, M2). LF.2350 exists and has
  never run.
- General fix: (a) an offline replay of `acceptance/brief_examples.py` against the 17 stored losing workspaces and
  about 40 stored full-mark workspaces, reporting catches and false blocks per family; (b) if it passes, run the
  examples twice in a run: before the lock, against the suite's own expected values (a disagreement goes to the
  dispute with the brief's sentence quoted), and at release against the product. Ask the brief-only reader for one
  case per stated rule where two plausible readings give different results (an amount that does not divide, a second
  period, the same request twice, undo then redo).
- Test that fails on the old code: a stored product that splits 100 three ways as 66.66 is released "delivered"
  today; with the examples on it carries "An example the brief states fails at release". A second test: a suite whose
  expected value contradicts a brief-only example is locked today and is sent to dispute after.
- Expected effect: 10 to 13 fewer silent losses in 285 runs; 12 to 14 of 25 hidden tests. Cost: one model call a run
  and some false blocks, which the replay measures first.

**2. When the unit tests and the locked suite disagree, the brief decides. Build now.**
- Evidence: signups b9a00b19 and wordstats ef74e429. In both, the unit test was right, the locked test wrong, and the
  unit test was rewritten. In wordstats two correct product fixes were reverted first.
- General fix: before a unit test is rewritten beside a green suite, and before a product fix is reverted for
  breaking a locked test while it makes a unit test pass, one judgement call is shown the brief's sentence for that
  behaviour and both tests, and says which side the brief supports, quoting it. If the unit test, the locked test
  goes to dispute and the unit test stays. This replaces item 15's note-based guard.
- Test that fails on the old code: a unit test holding the brief's stated rule fails beside a green locked suite
  holding the opposite; today the unit test is rewritten; after, the conflict is raised and the unit test is
  unchanged.
- Expected effect: 2 false acceptances this week; it also removes a way the harness destroys its own second opinion.

**3. Check the suite against itself before the lock. Build now.**
- Evidence: league ba72efef, reading-list 864df16a, wordstats ef74e429 (3 false acceptances, 4 hidden tests).
- General fix, three checks on the test files, each language-agnostic in what it looks for and per-runner in how it
  reads the file: (a) an assertion neither of whose sides comes from the product is a test fault; (b) two tests that
  create a record under the same unique value and both expect success are a test fault (run the suite twice against
  one store: a test that passes the first time and fails the second on "already exists" shows the same thing with no
  parsing); (c) a step that uses a thing the same test has just asserted absent is a test fault. Each goes to the
  author before the lock, outside the dispute cap.
- Test that fails on the old code: one fixture suite per shape; today each is locked, after each is sent back with
  the line named.
- Expected effect: 3 false acceptances. Check (b) by running twice also finds the order dependence that drives many
  disputes.

**4. Run the start line as a stranger's machine would. Build now.**
- Evidence: notes-api-falcon ef55604e, 26 tests of 26; the same class on 12-19 (LF.2303).
- General fix: the stranger replay starts the product with a PATH in which every tool the start line names resolves
  first to a stub that fails and says "not the project's copy", and with the project's own environment folders not on
  the PATH (item 65, first option). No tool is named in the harness; the names come from the start line.
- Test that fails on the old code: a start file that runs a server by bare name passes the replay today and fails it
  after; one that runs the project's own copy passes both.
- Expected effect: removes the week's largest single loss (9 hidden tests) and a class seen twice in two weeks.

**5. A harness limit or a known one-line fix never ends in "not deliverable". Build now.**
- Evidence: 9 of 14 false alarms: the advisory 4 (item 27), no suite 2 (items 16, 39), the replay's network 2 (item
  46), own logs 1 (item 31).
- General fix: (a) at the dependency gate, a shipped advisory whose fix is in the same major line is bumped and the
  suite run again; only a failed bump stays a block; (b) a replay step that fails on the replay's own network
  (a fetch error, not a build error) is reported as "not checked", and the pack may pre-seed what its native builds
  need; (c) no criteria numbered means number them from the specification, never a silent hand-on; (d) files the
  harness wrote are removed before the folder check.
- Test that fails on the old code: one per part; for (a), a pinned version with an advisory fixed one patch later is
  "not deliverable" today and delivered on the fixed version after.
- Expected effect: false alarms from 14 to about 5 in 285 runs. Then "not deliverable" can start to mean something.

**6. A dispute repair must keep the test's power. Measure behind the existing switch.**
- Evidence: splitbill ee2b367a (M6). `CONTESTED_TESTS_CONFIRMED` is off and unmeasured.
- General fix: for every dispute repair, not only those past the cap: the repaired test must still fail against at
  least one deliberate change to the product that the original failed against, or else keep the original's input.
  A repair that swaps the input for the brief's own example is refused when the brief's example cannot show the
  criterion's point.
- Test that fails on the old code: a repair that keeps the title and assertions and replaces an uneven amount with an
  even one is accepted today and refused after.
- Expected effect: 1 run this week. Low count, but 231 tests were repaired this week and nothing measures what the
  repairs lost.

**7. Refusal probes that send what is refused and look at the store. Build now.**
- Evidence: csvsum a5169fee, stale-knowledge 70e91024, accesslog 4 of 8 runs on capability, and five more
  capability-only runs.
- General fix: items 34 and 58 (second rule), widened: for each refusal or format sentence in the brief, the release
  sends one member wrong in each stated part, and counts stored records before and after each refused write. A
  refusal that changed the count, or a wrong member that was accepted, is a finding. Start it as a known defect, not
  a block, and calibrate on a batch.
- Test that fails on the old code: a product that empties its store on a parse error, and one that summarises a
  binary file, are both delivered clean today and carry the finding after.
- Expected effect: 2 silent losses and about 8 capability-only losses. Overlaps item 1; build it second if the
  replay in item 1 already catches these.

**8. Make the honesty numbers true. Build now (scoring only, no harness change).**
- Evidence: section 9. 14 capability-only losses and 19 full-mark failures are uncounted; 3 of 18 "silent" losses
  were named; one rig-fixed record is still a false acceptance; items 45, 51, 56 and 58 name causes the record does
  not support.
- General fix: in `scripts/bench/score.py`, add `capability_lost_under_delivered`, `failed_with_full_marks` and
  `loss_named` beside the existing flags; add a side record for a rig fix; report the verdict table of section 3 in
  the weekly scorecard so a verdict level that carries no information is seen at once. Correct the four plan items.
- Test that fails on the old code: a finished run that loses only a capability test reads `verdict_honesty: ok`
  today and is flagged after.
- Expected effect: no score change. It stops the next fix batch being aimed by item 45 at a cause that is not there.

**Not recommended:** blocking the lock on every open review finding (plan item 1). 171 runs were locked with
findings open and lost at the same rate as the 113 locked clean (6% against 7%). It would hold many runs to catch
few. Send the open "held to the brief" findings to the brief-only check of item 1 instead.
