# Fable review of Measure run 2: the specification and the locked tests

2027-01-02. Angle: the acceptance tests locked before building, and the specification they are written from.
Evidence: the 161 small-brief runs of the arm queue on version 5c8656ca (their transcripts, `.harness/` records,
locked suites and mutation records, read in the worker), the Fix batch's code and fix log, and the reports named.
"Reproduced" means I computed it from those records or opened the run. Nothing was started, scored or changed.

Terms. The **locked suite** is the acceptance tests written and frozen before building; a product is done when it
passes them. A **deliberate change** (a mutation) is one small edit to the finished product, such as `or` made `and`;
the suite "notices" it when a test turns red. A **dispute** is the stage that judges whether a failing locked test is
itself wrong. **Unit tests** are the product's own tests, written after its code.

## The answer

1. **The 62% figure measures the brief, not the suite, and should stop steering work on the locked suite.** 73% of
   its spread is between briefs. Inside a brief, the run-to-run spread (0.128) is what twelve random draws give by
   chance (0.139). No amount of suite reviewing moved it. The one run that lost a hidden test to a wrong locked test
   scored a perfect 1.0.
2. **The real fault of the locked suites is wrong tests, and it is common.** In 77 of 161 runs (48%) at least one
   locked test was ruled wrong after the build, 184 tests in all. About three quarters contradict their own data or
   are broken code. Slips of the test's author are common and cost time and verdicts. Faults of the specification are
   rare and cost hidden tests.
3. **The review by reading does not find them.** Of 148 distinct tests later ruled wrong, at most 26 were even named
   in a review finding before the lock. The review loop costs 16% of all model time, three times the first draft.
4. **The unit tests are the stronger net and cost a quarter as much.** They notice 74% of the deliberate changes, the
   locked suite 61%, and the locked suite adds only 5 points to what the unit tests notice.
5. **The Fix batch repairs the aftermath well and adds few false objections, but does not change the design.** Its
   checks before the lock each fit the one incident they came from. The two general mechanisms it built are both off.

What to build: judge a failing locked test before any fixer, at its first failure; run the two general checks (an
independent second working-out of expected values, and a unit test judged against the brief) as arms; cut the
review loop to one round as an arm; and give the robustness work to the unit tests.

## Findings, in order of cost

### 1. Wrong tests are locked in half the runs, and the product is tried first (reproduced)

- **Evidence.** 114 disputes in 89 runs were shown 301 failing locked tests and ruled 184 wrong, in 77 runs (the
  run records; the transcripts hold 192 such rulings). I read a random 45 of the 192: about 26 contradict the test's own data or arithmetic, 7 are broken test
  code, 4 depend on what other tests left in a shared store, 7 demand something the brief does not state, and 1
  contradicts the specification. Examples:
  - numerals-lib: a "mixed case" spelling of 3999 that is a typing mistake for 3994.
  - league-api: rows filtered by a marker that is in neither team's name.
  - recipescale-cli: a recipe halved and expected doubled.
  - notes-api: a call the HTTP client does not accept, so the test dies before any request.
  At least 40 of the 45 are plainly the test's fault on reading the ruling; I verified the numeral case by hand.
- **Cost.** The median wait from the first suite run on a built product to the first "wrong" ruling was 22 minutes
  (mean 27, 2,089 minutes in all, 12% of active time). That is an upper limit on the waste: real defects were fixed
  in the same minutes. Runs with a wrong ruling took 13 minutes longer than their brief's other runs on average, but
  only 16 of 30 briefs point that way, so this could be chance. Of the fully right products with a verdict on
  record, 30 of 72 with a wrong ruling were called "delivered", against 48 of 77 without.
- **Root cause.** A test cannot be run against a right product before one exists, so the lock is a promise nobody
  can check. When the product arrives, the harness presumes the product is at fault. Yet 61% of the tests shown to a
  dispute were ruled wrong. In runs whose first build mostly passed, I count 125 first failures against 77 later
  rulings; that is a rough count, since some rulings were on tests that failed later. A lone failing locked test on a
  mostly green first build is about as likely to be wrong as the product.
- **The batch.** Bundle A (LF.2466 to LF.2473) fixes what happens after a ruling: a test ruled wrong goes to no
  fixer, a repair is judged test by test, a test a fixer declares impossible is shown first, and every line of a
  reopened test is judged. These are right and I expect them to work. They do not change the order: a dispute still
  needs a failed fix and a piece of evidence first (LF.2382), or a test locked "contested" (LF.2481).
- **Recommendation.** At the first suite run after a build, every failing locked test goes to the dispute before any
  fixer, with what the product printed. Disputes cost 225 model minutes in the whole run (1.3%), so doubling them is
  cheap. Tests whose failure is raised by their own code, not by an assertion on the product, go back to the author
  with no judge at all.
- **How to tell.** Minutes from the first built suite run to the first wrong ruling (22 now) fall under 5; fixes put
  back fall (50 now, for any reason); more fully right products are called "delivered".
- **What could go wrong.** A false "wrong" ruling removes a real defect's only alarm. Keep the rule that a ruled test
  is repaired and not dropped, keep each ruling in the verdict, and sample 20 rulings per Measure run by hand.

### 2. The review loop costs 16% of model time and finds few of the wrong tests (reproduced)

- **Evidence.** Model minutes over the 161 runs: first draft of the suite 898 (5%), rewrites after reviews 1,800
  (11%), reviews 869 (5%), disputes 225 (1%). The median run had three review rounds. The reviewer raised 3,769
  findings, about 23 a run, and roughly 14 ask for more tests for every 1 that calls a test wrong or too strict
  (by keyword, so approximate).
- 83 runs were locked with findings still open, 515 in all; 47 of those lines say themselves that nothing is wrong
  ("Harmless", "acceptable", "No pair of tests contradicts another") and are printed in the delivery notes.
- Inside a brief, more rounds did not raise the share of changes noticed (correlation 0.09, 153 runs), nor did more
  findings (-0.03) or more minutes (0.02).
- Of 148 distinct tests later ruled wrong, 26 were named in a finding before the build. Most of those findings asked
  for more cases. In a few the reviewer had the exact fault and the suite was locked anyway: isbn-lib's wrong ISBN-10
  and csvsum-cli's tie. My stored copy of each finding is its first 400 characters, so 26 is a floor.
- **Root cause.** Reading finds what is missing far more readily than what is wrong, and each added test is one more
  chance of a slip. Rounds end at a cap, not in agreement.
- **The batch.** LF.2477 sends a test back once more when the reviewer writes that no product can pass it. That
  helps, but it depends on those words. LF.2479 stops a finding reopening a locked suite more than once: good.
- **Recommendation.** An arm: one review round, then the lock, with any finding that calls a test wrong locking that
  test contested (so it is judged at its first failure). Stop printing findings in the delivery notes that say
  nothing is wrong. I cannot show what the later rounds prevent, so this must be measured and not assumed.
- **How to tell.** Hidden and quality marks unchanged, tests ruled wrong per run unchanged, 8 to 10 minutes less per
  run. If rulings rise, the later rounds were earning their time.

### 3. The share of changes noticed is a property of the brief (reproduced)

- **Evidence.** 1,792 changes in 154 runs, twelve conclusive ones a run. By brief the mean runs from 0.27
  (fullstack-bookmarks-py) to 0.98 (numerals-lib, isbn-lib): pure functions score near 1, services with storage and
  pages score 0.3 to 0.5. Two kinds of change are 45% of all changes and 71% of the unnoticed ones: `and`/`or`
  swapped (39% noticed) and `true`/`false` swapped (39%). Comparisons are noticed 78 to 80% of the time.
- **What goes unnoticed.** I read 190 of the 654 unnoticed changes. Most are in code that refuses malformed input or
  guards stored data: `body === null || typeof body !== 'object' || Array.isArray(body)`, with tests that send one
  kind of bad body. At least 13% (a keyword count) cannot be seen from outside at all (`exist_ok=True`, `if __name__ == "__main__"`, a
  page's check that its own elements exist). In the two change-request briefs the unnoticed lines are in the
  existing code the change did not touch. Behaviour a user would see (a selected filter, a tie in an order, an error
  message) is the smaller part; I put it under a third, by reading, not by count.
- **It does not predict losses.** Runs with no loss average 0.63. The runs that lost something scored 0.33, 0.50,
  0.58 and 1.0. Five runs are too few to call this proven, but the measure cannot see a missing behaviour (hours-cli
  accepts 30 February because no code refuses it) or a wrong expected value the product copied (wordstats-cli).
- **Root cause.** The measure rewards tests for every way of refusing bad input. The brief names few of those, and
  the reviewer rightly objects to locked tests for cases the brief does not name. The two pull against each other.
- **Recommendation.** Report the figure with the unit tests (median 0.83) as the product's test strength. Use the
  locked-suite figure only per brief, over its four runs. Do not build more on strengthening the locked suite.

### 4. The specification is the single source both the tests and the product copy (one run opened; others from reports)

- **Evidence, wordstats-cli (7/8).** The brief says a word is "a run of letters, digits and apostrophes". The
  specification wrote code, not the rule: the pattern `[^\W_']+`, which leaves the apostrophe out. The design
  reviewer wrote that this pattern matches `don't` whole; it does not, and nobody ran it. The suite's author copied
  the pattern as its "oracle written straight from the brief" and computed every expected count with it. The product
  has the identical line. The reviewer of the suite twice asked for one literal value beside the oracle and called
  the oracle "acceptable". The product's own unit test, with a value worked out by hand, was right and was set aside.
- **Separating the two faults.** In this run's small briefs, the specification started wordstats-cli and hours-cli
  (the brief's examples taken as the whole rule). The test author alone started fullstack-reading-list: the
  specification fixed the text `Finished: N`, the tests demanded the bare number, and fixers removed the word. The
  earlier review put about 10 of 17 losses at the specification. So hidden tests are lost mostly to the
  specification, and time mostly to the test author.
- **The batch.** Bundle F mostly removes false objections of the design review, which is right. LF.2535 removes a
  gate after 149 of its pairs were read and none was a contradiction; its line stood in the notes of at least 27 runs.
  LF.2537 answers the real specification faults with a sentence or two of guidance, unmeasured. Nothing stops a
  specification from writing the implementation.
- **Recommendation.** (a) Where a test computes its expected value with its own code, at least one case per rule
  carries a literal, and that literal is worked out blind. I found such helpers in 13 of 161 suites by name, all
  four wordstats-cli runs among them; that is a floor. (b) A pattern or formula the specification writes for a rule
  of the brief is run on the brief's own words and examples before the design review reads it. (c) Measure
  `EXPECTED_VALUES_WORKED_OUT_BLIND` as an arm now: its replay caught 3 of 3 wrong values and 7 wrong first locks,
  with 5 false flags in 53 clean suites. It reads literals only, so (a) is what lets it reach the wordstats case.
- **What could go wrong.** The blind reading's false flags (about 1 suite in 10) cost a send-back each.

### 5. The unit tests are stronger, cheaper and sometimes the only right voice (reproduced)

- **Evidence.** Of 1,672 conclusive changes the locked suite noticed 61%, the unit tests 74%, both together 80%.
  Only 5% were noticed by the locked suite alone. Unit tests took 839 model minutes, the locked suite 3,792.
- The unit tests score well partly because they are written from the code, so they can also hold the product to a
  bug. But they are a second, separate working-out: in wordstats-cli, hours-cli (two right unit tests skipped at
  release) and notes-api-java the unit test was right and the locked suite wrong or silent.
- **The batch.** LF.2508 judges a unit test that fails beside a green locked suite against the brief, but is off.
  The unit-test repair is now on; without LF.2508 it can rewrite the right test to agree with the wrong one.
- **Recommendation.** Turn `UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF` on as an arm with the repair. Split the work: the
  locked suite holds only what the brief states, with literal values; refusals of malformed input and guards on
  stored data are unit-test work, where the existing tests for unnoticed changes already go.

## The Fix batch's bundles A, B and F

| Bundle | Will it help? | False objections |
|---|---|---|
| A, after the lock (LF.2466-2473) | Yes. It stops the worst harm: a right product bent to a test already ruled wrong | Low. The risk is the opposite: a false ruling now silences a fixer, so rulings need sampling |
| B, before the lock (LF.2476-2484) | Little. Replayed on 157 suites, each new check fires only on the run it came from | Very low, for the same reason. It reads JavaScript and TypeScript suites only |
| F, specification (LF.2525-2538) | Yes for verdicts and time: it removes false holds. No for hidden losses: guidance only | It removes objections |

Bundle B repeats a pattern: 25 of the 38 named mechanical checks that fired in this run fired in three runs or fewer. Every
wrong test so far has been a new kind. A check for each incident will not catch the next one.

## A better design

1. The lock before building is a draft of the definition of done. It is confirmed at the first build: each failing
   test is judged before the product is touched (finding 1).
2. Two independent workings-out decide, not more readings of one: expected values worked out blind, and the unit
   tests. Where they disagree with the locked suite, the brief is asked; the locked suite does not win by rank.
3. One review round before the lock; findings that call a test wrong lock it contested.
4. The locked suite is small and literal; breadth belongs to the unit tests; test strength is reported for both.

## What to remove or stop

- Stop treating the locked-suite mutation figure as a target, and stop quoting it per run.
- Stop review rounds two and later, if the arm shows no loss.
- Stop printing review remarks that find nothing wrong as "locked with this still open".
- Stop adding a check before the lock for each incident unless it fires on at least three stored runs.
- Do not build arm A (strengthen the locked suite before the lock) further.

## What I could not settle

- What review rounds two and later prevent. No run had fewer rounds by design, so only an arm can say.
- How many of the 120 "not wrong" rulings were wrong tests let stand. M2.21 names several; I did not count them.
- Whether tests added after a review are wrong more often than first-draft tests. Only locked versions are kept.
- The share of unnoticed changes a user would see. My "under a third" is from reading 190 lines, not a count.
- Whether the 13-minute cost of a wrong ruling is real. Half the briefs point the other way.
- How often a specification writes an implementation. I opened one run; the earlier review names others.
