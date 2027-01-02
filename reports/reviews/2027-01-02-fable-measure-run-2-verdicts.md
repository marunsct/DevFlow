# Fable review of Measure run 2: is the verdict true about the product?

2027-01-02. One angle of the deep review of Measure run 2 (frozen version 5c8656ca, 156 small runs). Read-only: nothing
was run, scored, deployed or changed. Runs are named by brief and line of the run queue ("arm line"). "Gap" means one
sentence of a run's release record; the verdict word is worked out from the kinds of gap a run has
(`src/app/completion_verdict.py`).

## 1. The answer

- **The 72 under-called runs are mostly the harness misreporting, not the products.** Of the 72 runs with full hidden
  and quality marks that were not called "delivered", I find a real fault in what ships in **7**, a true but trivial
  remark (a README sentence, a missing unit test, a rule only the specification made) as the only cause in about
  **19**, and a statement that was **no longer true or never true** of the shipped product as the only cause in
  about **41**. Five I could not settle.
- **The largest single cause is staleness: the release repeats sentences written about an earlier state of the
  product.** It accounts for about 26 of the 72 runs: review findings fixed before release, unit tests listed as "set
  aside" that pass in the release's own last unit run, and one unit result reused from two hours earlier.
- **The opposite error has the same root.** Two of the four real unmentioned losses were in the release record, as
  one sentence among 11 and 32 of the same kinds that are stale or false in most other runs. The verdict word could
  not tell them apart, and neither could a reader: a finished run carries a median of 13 such sentences, about 6,000
  characters, and a plainly "delivered" run carries 12.
- **The best signal in the record is treated as the weakest.** A unit test of the product's own that still fails on
  the shipped product was found in 9 runs; 5 of them had a real fault (4 lost a hidden, quality or capability test,
  and one drops hours from an invoice tool). The verdict calls this "with cuts", its mildest word, under the heading
  "set aside, not raised as defects".
- **The Fix batch repairs most of the stale and false sentences one kind at a time.** My estimate is that "delivered"
  rises from 77 of 149 full-mark runs (52%) to roughly 105 to 110 (about 72%). It leaves two things: findings of the
  code review after an escalation (13 runs, not touched), and true-but-trivial review findings (about 19 runs), which
  still make a right product "delivered with known defects".
- **What the verdict should rest on:** only what was measured on the shipped product at release, each sentence
  carrying the version it was observed on. A reading (a review finding, advice, a contract example) may change the
  word only when a check that runs fails on the shipped product. Section 5 gives the rule.

## 2. What I did, and what I take from others

- Worked out the deciding gaps of all 72 runs with the verdict code of 5c8656ca from the joined records; my counts
  agree with the batch report (77 / 48 / 16 / 6 / 2).
- Opened the shipped product in the worker's workspace for 38 of the 70 finished runs and checked the quoted code,
  file or behaviour against it, and against the brief in `benchmarks/<family>/brief.md`. For the other findings I
  judged the finding's own words against the brief; where that is all I did, the tables say "read, not opened".
- For all 27 full-mark runs with a "unit tests set aside" gap, compared the named tests with the release's own last
  unit run (`.harness/unit-result.json`, `.harness/quarantined_unit_tests.json`).
- Taken from the filed entries and not reproduced: that `npm link` failed for the sandbox's read-only folder (M2.47),
  that notes-api-php's shipped product passes its unit command (M2.18), the two guestbook page findings (M2.56).

## 3. The 72, classified

### 3.1 What decided each verdict

| Verdict | Runs | Deciding kind of gap (runs it is in; runs where it is the only deciding kind) |
|---|---|---|
| with known defects | 48 | a milestone or security review finding of a gating severity "still open" (28; 16); one "filtered below its severity" (9; 5); a code review finding after an escalation (13; 9); an interface contract line "not kept" (13; 3); the README's start line (2); "a brief requirement never built" (1) |
| with cuts | 16 | unit tests "set aside" only (11); a criterion shipped deferred (5) |
| not deliverable | 6 | the CI file's test command fails (3); a harness probe (3) |
| failed | 2 | the whole-run time limit with 12 locked tests failing on a right product (notes-api, arm line 2); a locked suite that could never reach the service (tasks-api-change, arm line 75, M2.22) |

### 3.2 The stated defects, one by one

| Kind of statement | Counted | Real | True, trivial | Already fixed | False | Not settled |
|---|---|---|---|---|---|---|
| Review findings that decided a verdict (milestone, security, code review) | 84 | 8 | 40 | 23 | 8 | 5 |
| Interface contract lines "not kept" | 20 | 0 | 2 | 0 | 16 | 2 |
| Runs with "unit tests set aside" (27 runs) | 27 | 6 still fail | - | 19 all pass at release | - | 2 moved away |
| Criteria shipped deferred (the 5 "with cuts" runs) | 5 | 0 | - | - | 5 | - |
| Blocks of the 6 "not deliverable" runs | 6 | 1 | 2 | 1 | 2 | - |

How to read the columns. **Real:** a person using the product, or following its README, meets it. **True, trivial:** the
sentence is right about the shipped files, but it is about a document's wording, a test that was not written, dead
code, a file edited by hand, or a rule that only the run's specification states and the brief does not. **Already
fixed:** the shipped file no longer holds what the finding quotes. **False:** wrong about the product when written.

**The 8 real findings (6 runs; the seventh real case is hours-cli 28, under "not deliverable" below).** Opened and
confirmed in the shipped code or file:
- hours-cli (arm line 117): lines of a client spelled with other capitals are dropped from that client and from the
  total (`src/aggregate.js`, the `continue` after a lower-cased key). No hidden, quality or capability test sees it.
- dupes-cli (72): `if directory == directory: raise`, so one unreadable folder ends the whole scan (M2.20).
- csvsum-cli (99): the file is cut with `splitlines` before the CSV reader, so a quoted cell holding a line break
  becomes several rows.
- accesslog-cli (74): the 209-line README was replaced by five log lines; the release wrote a 39-line one (M2.23).
- splitbill-cli (142): the README's worked example shows figures the program never prints (M2.57).
- notes-api-change (34): the start script installs packages from the network; an id of Unicode digits answers 500.

**The 23 already fixed (17 runs).** Examples opened: tipsplit-page (25) "the page does not work opened from disk"
while `index.html` loads plain deferred scripts; notes-api-csharp (17) "the file does not compile" on a product that
passed 9 of 9; notes-api-rust (57) "health answers a bare string" while the struct derives its serialiser;
notes-api-js (93) three findings, all three gone; wordstats-cli (19) both gone; csvsum-cli (29) both gone, 110 unit
tests pass; openhours-lib (73) both gone; splitbill-cli (59) and shortlinks-api (8) "test files missing" that are there.

**The 8 false (3 runs).** notes-api-falcon (79): six findings at "high" say "the code the harness serves is not the
code that was built". The start file runs the Falcon service; the harness's own facts named a stub planted by a
replayed setup as the served module (M2.24). notes-api-go (85): "README.md does not exist" after the harness wrote it.
dupes-cli (149): "the brief has a requirement never built" from a list of what is out of scope (M2.62).

**The 40 trivial (about 19 runs where nothing else decided).** About 14 are "a unit test the plan named was not
written" or "the unit suite is red for a wrong assertion"; about 10 are README sentences; about 15 hold the product to
the specification where the brief is silent. The largest family of the last kind is one question asked in seven
notes-api runs: what a `body` that is not text does. The brief does not say. The specification said "stored as empty",
the harness's edge probe demanded a refusal, and the review then reported whichever the product did (M2.30, M2.48).

**Contract lines: 16 of 20 false.** Opened against the brief: textkit-lib (15, 83) four lines where the product
does exactly what the brief states and the specification's example is wrong; isbn-lib (7) `030640615x` is not a valid
ISBN-10, so the `ValueError` is right; splitbill-cli (142) two lines from the wrong worked example. From the entries:
`npm link` four times. From the line's own words: a start command expected to exit 0, and a test command expected to
print the sentence "pass/fail per unit test".

**Set-aside unit tests: 19 of 27 runs stale.** In 19 runs every test named as set aside is recorded as passed in the
release's own last unit run. Nine of the eleven runs that were "with cuts" for this alone are in that group; they were
plainly delivered. In 6 runs the tests still fail and are marked skipped; see section 4.

**Deferred criteria: the product met all five.** textkit-lib (68, 138): the locked test expects 2 words in a text with
one, and an accent folded that the brief keeps; the dispute ruled both tests wrong and the criterion still shipped as
a cut. isbn-lib (111): a good repair of the tests was undone (M2.38). signups-api (27) and notes-api-ruby (65):
criteria about the suite itself or about a restart the suite cannot perform.

**Not deliverable: one of six deserved a warning.** hours-cli (28) ships a test file named "deliberately failing", so
`npm test` fails for a stranger; the harness caused it, by taking "the suite reports pass or fail by itself" as a
criterion to test (M2.10). guestbook-app (141): the probe sent `created_at` values to a service that rightly sets the
time itself. guestbook-app (26): two elements share a label. notes-api-php (66): a unit run cut short two hours before,
with an empty fingerprint, judged as the product's. league-api (1): a 19,599-character team name is refused by a 10 kB
body limit. notes-api-stale-knowledge (139): one unit test on the `body` question above.

### 3.3 Which part of the harness produced the wrong ones

| Part | Runs of the 72 it decided (about) | How |
|---|---|---|
| The release's list of open findings, set-aside tests and kept unit results | 26 | nothing re-reads the shipped product; a sentence stays until another review happens to contradict it |
| Milestone and security reviews | 19 | "major" is given to a missing test, a README word and a specification-only rule as readily as to lost data |
| The interface contract check at release | 3 alone, 13 in all | the specification's examples are trusted over the passing suite and the brief |
| Locked tests a dispute ruled wrong | 5 | the criterion is deferred, and a deferral is reported as a cut in the product |
| Edge and page probes | 3 | the probe's general rule overrides what the brief or the specification says of the field |
| Things the harness planted | 4 | a replayed setup's stub, a criterion about the suite |

## 4. The opposite error: why four losses were not seen

| Run | Lost | Was it in the release record? |
|---|---|---|
| wordstats-cli, arm line 42 | `it's` counted as two words | Yes. The set-aside unit test is named `test_count_text_treats_an_apostrophe_as_part_of_a_word` with its assertion. It was one of 11 gaps, filed as a cut. |
| fullstack-reading-list, 134 | the finished count has no label | Yes, twice: a specialist's advice "does not show the form 'Finished: N'" and a blocking finding that the locked suite contradicts itself on that text. They were 2 of 32 gaps. |
| hours-cli, 132 | 30 February accepted | No. The intake's note says only "as the brief states it, nothing added". Eleven unit tests were skipped; none is about dates. |
| notes-api-change, 148 | a delete answers 204 with a body | No. No check keeps a connection open (built: LF.2562). |

**Finding A. A unit test still failing on the shipped product is the strongest signal, and it is filed lowest.**
- Evidence: among the 153 finished runs, 9 shipped with unit tests of their own really failing (skipped at release or
  shipped failing). Five had a real fault: wordstats-cli 42 and hours-cli 132 (silent losses), league-api 131 and
  pantry-api 20 (capability losses), hours-cli 117 (the dropped hours, where the skipped test is named "aggregate never
  merges a case variant"). Among the other 144 runs, 11 lost anything (8%). By the gap's wording alone it is 4 of 12
  against 11 of 141 (p = 0.02). The numbers are small and I looked for the pattern after seeing the cases, so it could
  be partly chance.
- Root cause: the rule was calibrated in November on 94 runs, when 22% of all runs lost a test and most failing unit
  tests were wrong tests. Both have changed. The stale "set aside" lines (19 of 27 runs) then buried the few true ones.
- The batch: LF.2512 removes the stale lines, which uncovers the signal. LF.2508 judges such a test against the brief,
  but is off and is a model's judgement. "Each named failing unit test gets one fix of its own" is left over (M2.55).
- Recommended: once LF.2512 is live, a unit test that fails on the shipped product goes to one fixer who may change
  the product or the test and must say which was wrong; if it still fails, the verdict names it first, as a known
  defect and not as a cut. Build the M2.55 leftover for every such test, not only after a hold.
- It worked if: runs shipping a failing unit test fall, and of those that remain, the share with a loss stays well
  above the rest. It could go wrong by spending a fixing stage on wrong tests; cap it at one pass and count both outcomes.

**Finding B. The record is too long for a true sentence to be seen.** 2,130 gap sentences over 153 runs; 699 are
"Assumed at intake where the brief does not say" (most ending "as the brief states it, nothing added") and 515 are
"The suite was locked with this still open". Recommended: do not print an assumption that adds nothing; print the
suite's open remarks only when the release's deliberate-change check confirms the weakness. No score changes; the
measure is sentences per delivered run (12 now) and whether a loss's sentence is within the first five.

## 5. What the verdict should rest on

**Finding C. Staleness is one defect, and the batch fixes it five times.** LF.2510 (milestone findings a later review
no longer raises), LF.2511 and LF.2564 (a kept unit result), LF.2512 (set-aside tests that pass), LF.2513 (notes about
a start file and a README) are each right. Each is a separate comparison written for one kind of sentence, and two
kinds are left out:
- findings of the code review after an escalation (`review_after_escalation.py`): 13 runs, 9 of them on this alone;
  of the 15 findings, 3 were already fixed, 1 is real, and 3 are remarks that "this batch changed no product file";
- a milestone finding raised at the last review and fixed by the work that followed it, with no review after.
  `review_rounds.from_the_last_review` keeps it ("raised at the last review, or since").
- Recommended, in place of more point fixes: every release sentence records the product fingerprint it was observed
  on and the files it names. At release, a sentence whose files changed since is measured again if it has a check
  (the quoted code still in the file, the test run, the request sent), and otherwise printed under "said earlier, not
  checked again", where it cannot change the word. `measured_after_the_pass` (LF.2439) already does the quote check
  for one case; use it for every finding.
- It worked if: in a sample of 30 known-defect runs, no finding quotes code the shipped file does not hold (now 23 of
  84). It could go wrong by dropping a true finding whose quoted line merely moved; compare by content, not line number.

**Finding D. A reading should change the word only through a check that fails on the shipped product.**
- Evidence: 40 of 84 deciding findings are true and trivial, 8 are real. Severity as the reviewer writes it does not
  separate them: the six false falcon findings were "high", the missing contrast test "major", the dropped hours "major".
- The mechanism is built and was off: `REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS` (LF.2442) makes a gating finding carry a
  command or request, runs it, and makes the finding a note when the check does not fail. On my sample it would have
  turned the missing-test and README findings (about 24) into notes and kept the real ones that can be shown by a
  command (hours, dupes, csvsum). It accepts a quote of the interface contract as grounds, so the specification-only
  findings (about 15) would stand.
- Recommended: (1) measure that switch next, with the check run again at release; (2) accept as grounds only the brief
  and the numbered criteria, not the contract's examples; (3) give findings about documents and about tests their own
  two headings in the delivery, outside the verdict word, as LF.1645 already does for test files after an escalation.
- The verdict then has four inputs, all measured at release: the locked suite, the stranger's install, start and test
  commands, the probes, and findings whose check fails. "With known defects" would mean "a named check fails".
- It worked if: of full-mark runs, 85% or more are "delivered"; and of runs "with known defects", the share that loses
  a hidden, quality or capability test rises well above the share among "delivered" (now 17% against 5%, p = 0.06,
  and in only 1 of those 9 did the stated defect name what was lost). It could go wrong by hiding a real fault that
  cannot be shown by a command, such as the README with wrong figures; LF.2524 runs README examples, which covers that one.

**Finding E. A test ruled wrong should not become a cut in the product.** Five runs. The batch has LF.2472 (a test
named impossible is judged) and LF.2484 (criteria about the suite). Recommended beyond it: when the dispute rules a
locked test wrong and the criterion's other tests pass, the release says "one test of AC-n was wrong and is left out"
as a note. It could go wrong if the ruling is wrong; the frozen-week review found the dispute right in 6 of 7.

**Will the batch correct the verdict? Mostly, not at the root.** My estimate, by the deciding gaps of each run:

| Group | Now | Likely plain "delivered" after the batch | By |
|---|---|---|---|
| with cuts | 16 | 11 or 12 | LF.2512 (9), LF.2484, LF.2472 |
| not deliverable | 6 | 2 or 3, and 2 more move to "known defects" | LF.2531, LF.2534, LF.2511, LF.2484 |
| with known defects | 48 | 15 to 17 | LF.2510 where a later review exists, LF.2520 to LF.2522, LF.2513, LF.2526, LF.2549 |
| failed | 2 | 1 | the M2.22 fixes |

That is an estimate from reading, not a replay: the new sentences are worded differently, so the stored gaps cannot be
run through the new code. About 40 full-mark runs would still be under-called, 7 of them rightly.

## 6. What to remove or stop

- Stop adding a sentence prefix to `completion_verdict.py` for each new check. The file holds about 60 patterns and
  two were added in this batch. Give each check one field, "what it measured and on which version", and let the
  verdict read the field.
- Stop listing "Assumed at intake ... nothing added" and unconfirmed "suite was locked with this still open" lines
  in the release record (1,214 of 2,130 sentences).
- Stop calling a deferred criterion a cut when its only failing test was ruled wrong.
- Keep "a review finding filtered below its severity" (I expected to recommend removing it): of its 10 findings in 9
  runs, 3 were real, the best share of any kind (3 fixed, 2 false, 2 trivial). Put it through the same check.
- Do not keep the interface contract's examples as a judge of the product at release. After LF.2520 they can only
  add a note or repeat what the suite shows; 16 of 20 were false.

## 7. What I could not settle

- web-todo-react (arm line 11), "584 code lines against the brief's 500": my rough count of the shipped source is 473.
  I do not know which file set the reviewer counted (LF.2538 now counts it at release).
- splitbill-cli (24), isbn-lib (7) and league-api (77): code review findings that say "this batch changed no product
  file". They are about the work, not the product; I did not trace what the product lacks.
- How many of the stale milestone findings LF.2510 will really clear: it needs a later review of a changed product,
  and I did not read each run's review history. The 15 to 17 above assumes most have one.
- signups-api (108): two set-aside tests were moved out of the product, so I could not see whether they would pass.
- hours-cli (28): two contract lines that "exited 2" on files I did not find.
- "Trivial" is my judgement. For about half of the 40 I read the finding against the brief without opening the file.
- Whether the unit-test signal of Finding A holds outside this run. The frozen week's records would show it.
