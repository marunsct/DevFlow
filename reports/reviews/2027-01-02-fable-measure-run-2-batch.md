# Fable review of Measure run 2, angle "batch": the code of the Fix batch

2027-01-02. Read only. The subject is the Fix batch itself (`git diff 5c8656ca 345196818`: 10,976 added lines in 197 source
files, 23,698 with tests and documents), not the runs. The batch is deployed and not yet measured.

## The answer

The batch is carefully built and most of it will do what it says. I found **two faults that can change a run's outcome and
should be fixed before the next measuring run**, two that act only in rare conditions, and two small ones. None comes from a
bad merge: the eight files that two bundles both changed were combined correctly, and a linter finds no undefined name in the
194 changed Python files. The faults are in new checks that were never run against the stored products of Measure run 2.
When I did that for three of them (under ten minutes, read only), one of the three turned out to object wrongly on a product
that had passed every hidden test.

That is the root finding. The batch adds about 40 new deterministic checks and exemptions in one day. Each was tested on the
one case it was written for. Only a few were replayed on the 178 stored workspaces, and those few (LF.2533, LF.2535) are the
ones whose fix-log rows report false alarms found and removed. A replay before the merge is cheap and is the missing gate.

What I reproduced myself is marked **reproduced**; everything else is read from the code or taken from a report, and says so.

## Findings, in order of what they can cost

### 1. A correct "is this a number" guard is reported as a fault that breaks the product (reproduced on a real product)

- **What.** LF.2506 adds a check that a line compares a value with itself (`analysis/compared_with_itself.py`). It is graded
  `BREAKS`, the highest grade, and its text tells the fixer "compare it with what was meant, or take the condition out".
  Comparing a value with itself is also the standard way to ask "is this not NaN" (not-a-number): `x == x` is false only for NaN.
  The module knows this for `x != x` and leaves that alone, but not for `x == x`.
- **Evidence.** I ran the check, as deployed, over the 178 workspaces of Measure run 2. It fires twice. One is the fault it was
  written for (dupes-cli, `if directory == directory`). The other is csvsum-cli run-7aca523a (9/9 hidden tests), line 88 of
  `csvsum/summarize.py`: `return number == number and number not in (float('inf'), float('-inf'))`. That line is right: it
  refuses NaN as a number. So one of its two findings on real products is false (two is a small sample).
- **What it can cost.** A fixer that follows the text removes the guard, and a CSV cell reading `nan` then counts as a number.
  The harness would have put a fault into a product that had none. The same form in JavaScript (`value === value`) is flagged too.
- **Recommended change.** Do not raise it where the same value is a number by the look of the lines around it (a `float(`,
  `Number(`, `parseFloat(`, `NaN`, `isnan`, `inf` within a few lines), grade the rest as a note to the reviewer and not a
  defect for a fixer, and say in the text that the form may be a NaN test.
- **How to tell it worked.** Replayed over the same 178 workspaces it names dupes-cli and not csvsum-cli.
- **What could go wrong.** A real self-comparison of a number goes unreported; the mutation check still catches that one.

### 2. A type-check defect is closed without a fix when the compiler's message contains a union type (reproduced)

- **What.** LF.2540 runs the pack's type check and raises "Two files of the product do not fit together" with the compiler's
  messages joined by ` | `. To decide whether the defect still stands, `stacks/type_check.still_raised` cuts the stored text
  at ` | ` again. TypeScript writes union types the same way (`Type 'string | undefined' is not assignable to type 'string'`),
  so such a message is cut in its middle and no longer matches what the compiler says now.
- **Evidence.** Calling `still_raised` with a defect built from that message, on an unchanged product, returns False. With a
  message that has no union type it returns True. The caller (`engineering.py`, two places) then records "The type check no
  longer reports what it named" and closes the defect.
- **What it can cost.** The case LF.2540 was built for (a medium product whose page and its part disagree) goes unrepaired
  whenever the message names a union type, which optional properties produce. Eleven pack files use the TypeScript check.
  The defect is raised again after the next code change and closed again, so it also costs rounds.
- **Recommended change.** Compare the other way round (the compiler's message starts with the stored piece), or store the
  errors as a list in the defect's evidence and read that, not the sentence.
- **How to tell it worked.** The script above returns True for both messages.
- **What could go wrong.** Nothing I can see; it only makes the check stricter about closing.

### 3. The memory guard does not stop the stage it is meant to stop (reproduced)

- **What.** LF.2545 watches each worker process and, past a third of the container's memory, raises `GrewTooLarge` inside the
  threads that work for the run. `GrewTooLarge` is a `MemoryError`, which Python counts as an ordinary `Exception`. The
  harness has 2,116 places that catch every `Exception` and carry on ("never raises"), 54 more than before the batch.
- **Evidence.** I ran a thread that calls one such harness function in a loop and let the guard act on it 20 times. The
  thread never stopped: each time the exception landed inside a "never raises" handler and was swallowed.
- **What it can cost.** The guard fires rarely (one known case in Measure run 2, which took down every run in the container).
  When it does, the stage does not fail with a memory reason as the plan says. Instead one arbitrary check answers "nothing
  found", the process keeps growing, and the container is killed as before. The plan's note "watch for stages failed by
  `GrewTooLarge`" will see none and read that as good news.
- **Recommended change.** Derive `GrewTooLarge` from `BaseException`, catch it once where a stage is run, and fail the stage
  there. Keep the stack dump, which is the useful part.
- **How to tell it worked.** The same script ends the thread on the first act.
- **What could go wrong.** An exception raised at an arbitrary point can leave a half-written record; that risk exists today.

### 4. A test broken by a fix the harness could not measure is recorded as "unstable" (reproduced; rare so far)

- **What.** LF.2503 runs a locked test again before a fix is undone for it. If the test also fails on the product as it was
  before the fix, the harness records "it passed once before a fix and failed when run again on that same product" in
  `.harness/unstable-tests.json`. That is only true if the earlier measurement was of that same product. It is not when an
  earlier fix was kept unmeasured: `after_a_fix` commits such a fix and keeps the old measurement as the baseline.
- **Evidence.** `what_it_broke` is not given the baseline at all, so it cannot tell. Called with a test that fails after the fix
  and before it, it records the test as unstable. From then on that test undoes no fix, and its criterion goes to the judge
  of the tests with the sentence "measured both passing and failing on one product, nothing changed in between", which is false.
- **How often.** In the 178 workspaces of Measure run 2 no fix was kept unmeasured (I counted the commits), so this did not
  happen on the old version. The batch adds a new source: LF.2541 sizes a command's container from free memory and marks a
  harness measurement "unmeasured" when it is ended at a limit lowered for want of room. With eight runs at once that will occur.
- **Recommended change.** Pass the baseline's commit to `what_it_broke` and record "unstable" only when it is the fix's base;
  otherwise only leave the test out of what this fix broke.
- **How to tell it worked.** A test for that case; and no entry in `unstable-tests.json` whose test fails in every later run.

### 5. Smaller faults

- **A ruling on one test covers every test of the same title (reproduced).** `ruled_wrong.is_ruled_wrong` compares only the
  last part of a test's name. A test ruled wrong in `notes.spec.ts` also exempts "returns 404 for an unknown id" in
  `tags.spec.ts`: it no longer counts against a fix and its defect goes to no fixer. Compare the file as well.
- **A review finding is dropped when git cannot say what the product is.** In `sprint/review_rounds.py` an empty fingerprint
  counts as "the product changed", so every finding of an earlier review reads as answered. LF.2564 fixed the same mistake in
  the other direction for unit runs. An empty fingerprint should answer nothing. (Read, not reproduced; rare.)
- **The two-rounds stop is now stronger than the rule Measure run 2 measured, and its fix-log row says the opposite.**
  LF.2502's row says the comparison "needs one fix round after the new plan". The code ends the fixing after that one round
  when an earlier attempt measured the same state; before, two rounds under the new plan were needed. The switch is off, so
  no run is affected now. It is listed as an arm for the next queue: that arm would measure a different rule.

## What I checked and found sound

- **The merges.** `git show --cc` on the thirteen merges shows eight source files that two bundles both changed
  (`engineering.py`, `delivery.py`, `locked_test_judged_first.py`, `release_docs.py`, `completion_verdict.py`, `contract.py`,
  `languages.py`, `principal_architect.py`). Each keeps both sides; the import one merge moved (`dataclasses` in
  `stacks/contract.py`) is still at the top of the file.
- **Files the run made by running the product (LF.2489).** Replayed over the 178 workspaces: it would remove something in 17.
  Everything I read was right to remove: 102 leaked temporary-home folders, test reports, probe programs, a test database and
  a signing key in two seeded runs. The compiled servers it names in four notes-api-go runs are rebuilt by their `start.sh`.
  One caveat: in one medium run an agent had installed a browser inside the suite's folder, and the check would delete the 14
  program files out of it and leave the rest. Remove or keep such a folder whole.
- **The kept-connection probe (LF.2562, LF.2563).** Read against the HTTP rules: it skips HTTP/1.0, an answer that says
  `Connection: close`, 5xx and interim answers, allows a length on a 304, asks twice before it reports, and has a module for
  both runners. I did not run it against real servers.
- **The brief's size limit (LF.2538).** Three of the 50 benchmark briefs state one (the web-todo family), as intended.
- **A failed unit run with no test (LF.2486 family).** It reads as a pass only when the project holds no unit test file and
  none is planned, so a test file that fails to load is still a failure.
- **Where stack knowledge lives.** The type check, the existing-project commands and the driver table are in `stacks/` or a
  pack. Only Python has commands for a product the harness did not build; other languages fall back to the chosen pack's.

## Stepping back: what the harness now holds

Counted in this tree: 721 Python files and 272,784 lines under `src/app` (669 files at 5c8656ca); `workflow.py` alone is 11,721
lines; 207 switch declarations; 51 integration checks; 12 design checks on the specification; 10 probes added to a green test
round; 87 different record files under `.harness/` (78 before); 664 named limits (`MOST_...`, `LEAST_...`); 2,295 test files.
From `docs/measuring.md`: of 90 switches that are on, 72 have never had two runs with the switch off; of 55 that are off,
42 have never run on once. So most switches have never earned or lost their place by a record.

Where bundles meet, the same question is now answered in several places:

- **"Does this failing locked test count?"** Inside `after_a_fix` a broken test passes through six filters in a row (ruled
  wrong, seen both ways, run again, contested past repair, net gain, tests-only). Before a fixer is sent there are five more
  routes (ruled wrong, unstable, settled by the suite, the page check, a fixed page text). The standing of a test is kept in at
  least four files. Findings 4 and 5 are both faults of this spread.
- **"Is this finding still open?"** Rounds, review marks, product fingerprints, a filter record and `still_raised` functions
  per check each decide a part. Finding 2 and the fingerprint point in 5 come from here.

What would lower the risk of the next batch, in order of value:

1. **A replay gate for every new deterministic check.** Before merge, run it over the stored workspaces of the last Measure
   run and read every hit. A `loop.sh replay-check <module.function>` that does what my two scripts did is an hour's work.
   It would have caught finding 1, and it showed that `fixed_page_text` (125 lines) matches one run of 178: its own.
2. **One record of each locked test's standing** (right, ruled wrong, unstable, contested, awaiting a ruling), written by
   disputes and measurements and read by one function that both the fix guard and the fixer dispatch call.
3. **A rule for single-case checks.** A check that fires in no run of a Measure run other than the one it was written for is
   removed or folded into the model's reading before the lock. The narrow English readers (`fixed_page_text`,
   `fixed_by_the_specification`, `stated_for_a_field`, `new_work_on_kept_files`) are the candidates.
4. **Count what "never raises" hides.** `degraded()` already names each swallowed failure. Put the count per run into the KPI
   record and hold the number of broad handlers with a ratchet, as is done for stack tokens outside `stacks/`.
5. **A ceiling on open switches.** Build in those on for hundreds of runs with no loss; delete those off and never run by
   their review day. Seven new switches arrived off in this batch, and the table already has 49 unmeasured off switches.

## What to remove or stop

- **The two-rounds stop** (`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`). Measure run 2 says leave it off (no time saved, one
  product lost). The batch made it stronger. Take it out of the arm queue, and remove the cross-attempt rule with it.
- **`OPEN_POINTS_HELD_TO_THE_BRIEF`** failed its own replay (the plan says so) and is 404 lines. Remove it or rebuild it; do
  not leave it as a switch.
- **The `BREAKS` grade of the self-comparison check** until finding 1 is fixed.
- **Stop merging always-on checks without a replay** (point 1 above).

## What I could not settle

- How often a type-check defect's messages all contain a union type. I did not run the compiler on stored products.
- How many type errors the packs call "certain" occur in products that run and pass (for example a property the types do not
  know). If many, LF.2540 will raise major defects on right products. Count "do not fit together" defects in runs with full marks.
- Whether a `GrewTooLarge` that is not swallowed ends as a failed stage or a failed run.
- Whether findings dropped by LF.2510 were really fixed: it relies on the later review being shown them. I did not open
  transcripts for this.
- The time cost of running the suite up to twice more before a fix is undone (LF.2503) on a medium product.
- Not reviewed: the cache changes LF.2456-LF.2462 beyond their rows (most are behind switches), the scoring scripts
  (LF.2497, LF.2498), the UI, and the two model-judged switches that are off. I ran no test suite and called no model.
- My scripts are in `/tmp/claude-1000/s/287417583506/scratchpad/x/` (`ci.py`, `tc.py`, `guard.py`, `un.py`, `rw.py`,
  `replay_left.py`, `replay2.py`); the scratchpad does not survive a reboot.
