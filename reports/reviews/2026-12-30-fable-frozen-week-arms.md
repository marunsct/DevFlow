# Fable review of the frozen week: the arms (A, C, D, E, LF.2338, U2)

2026-12-30. One angle of the frozen-week deep review. Read-only; nothing was changed, started, stopped or scored.

Question: do arms A, C, D and E, LF.2338 and the sealed command containers (U2) earn their place?

## 1. Verdicts

| Switch | What the week shows | Recommendation |
|---|---|---|
| **D** `UNIT_TESTS_RUN_WHEN_WRITTEN` (LF.2349) | "Delivered with cuts" falls from 31 of 152 runs to 16 of 151 (-10 points, -18 to -2). Test rounds fall by 1.0 a run. Runs that end "only the unit tests fail" fall from 19 to 10. No loss of hidden score. It acted in 143 of 151 on-runs. | **Keep on, no switch.** It is a quality change with a measured benefit. |
| **E** `SPECIFICATION_SIZED_TO_THE_BRIEF` | Active time -24 minutes a run (-42 to -5), wall time -33 minutes, 24 fewer model calls. Silent losses 5 of 151 against 13 of 152. Hidden score not measurably changed (-1.5 points, -5.1 to +2.1). It acted in 151 of 151 on-runs. | **Keep on, keep the switch** (it is an efficiency change). The time gain is settled. The honesty gain is promising but not proven. |
| **A** `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK` (LF.2347) | The scorer's mutation score of the locked suite rises 0.62 to 0.77 (+0.15, +0.11 to +0.20). With the unit tests it rises only 0.82 to 0.85. It costs about 14 minutes a run. It cannot change the product of the run it acts in, and no product measure moved. | **Keep behind the switch and keep measuring**, but on change-request chains, not on more one-shot builds. Fix two faults first (section 5.1). |
| **C** `FINDINGS_CLOSE_ON_A_FAILING_CHECK` | No measure moved in its favour. It did nothing in 74 of 152 on-runs. Where it sent a work order back, second-pass time was 22 minutes higher. 23 of 51 judged findings were dropped for a quoting rule without their check being run. | **Turn off.** Rework it as two switches before any new test. |
| **LF.2338** `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` | No off arm. It tried 284 file rewrites in 109 of 303 runs and kept 132. Against the eight days before the week, the outcome it targets did not improve (9.3% then, 12.5% now with D off). Two false acceptances are tied to it in the plan (item 15). | **Keep measuring: it must be an arm** in the next queue, crossed with D. Until then it is on by owner decision but unproven. |
| **U2** sealed command containers | No off arm. Non-model minutes a run did not rise (-0.7, -4.1 to +2.7, against the eight days before). One failed run is tied to it for certain (fixed, LF.2372, not deployed), one more probably. | **Keep on, no switch.** It is a safety change, not a quality bet. Deploy LF.2372. |

Two findings about the measurement itself matter as much as the verdicts:

1. **`loop.sh arms analyse` with no `--commit` compares the week's runs with 650 runs from before the week.** Its "off"
   groups hold 451 to 819 runs. Every "clear of zero" second-pass figure it prints (+13 to +25 minutes for all four
   arms) is the week against the past, not on against off. With `--commit cba9b18e` it is honest but reads only 161
   of the 303 scored queue runs.
2. **The week was not one harness version.** The brief says cba9b18e ran from 12-23 08:55 JST. The ledger says the
   queue ran on five versions before 12-25 09:23 JST: 148 of 303 scored queue runs are on 57de4b64, 1c95d483,
   b8430861, c25e5891 or mixes of them. `git diff 57de4b64 cba9b18e -- src` is 13 files and 640 changed lines (the
   paced clock, the time budget, the sandbox, the junit reader). The arms are still fairly compared, because each
   version block holds each arm on in about half its runs (section 2.3). Week-wide totals are not one version's.

## 2. What I measured and how

### 2.1 The runs

- The queue: `reports/arms/arm-queue.json`, 312 lines, 39 families x 8. `data/loop/arm-queue-taken.json`: 304 lines
  started, 8 left (`loop.sh arms status` agrees).
- 303 of the 304 have a scored record in `data/bench/`. The one without is ARM 208 (tasks-api-change, arms D and E,
  `EmptyInputError: Received no input for __start__`). It is a failed start that no tool counts.
- A run's arms are its queue line's. I checked them against the database's `switch_overrides` for five runs and they
  agree. The ledger column `switches_on` is wrong for five runs (section 7, item 7).
- The design is balanced: each of the 16 on/off combinations has 19 runs (one has 18). Each pair of arms meets in
  75 or 76 runs per cell. So one arm's effect is not another's.
- Outcomes of the 303: 147 delivered, 78 delivered with known defects, 47 delivered with cuts, 14 not deliverable,
  17 failed. All 14 "not deliverable" runs passed every hidden test: every hold this week was a false alarm.

### 2.2 The method

- On minus off within family, weighted as `arms.py` weights it (n_on x n_off / (n_on + n_off)), with a 95% interval
  from the spread pooled within family and arm. I rewrote this independently and it reproduces `arms.py` on the
  same runs (mutation +0.17 on cba9b18e in both).
- Checked three more ways: a joint model of all four arms with family effects and robust errors; a permutation test
  that shuffles the arm labels within family (4,000 shuffles); and the same figures on completed runs only.
- Measures: hidden score, quality, capability, mutation (base and with unit tests), silent loss, false acceptance,
  false alarm, clean delivery, verdicts, active, first-pass, second-pass and wall minutes, defects, test rounds.
- **Multiple comparisons.** About 24 measures times 4 arms were read. Four or five "clear of zero" results are
  expected by chance. I trust a result only when it has a mechanism and a second measure agrees.
- Whether a switch acted: the ledger's `switches_fired` and `switches_reached`, the workspace records
  (`.harness/acceptance.json` key `strengthened_before_lock`, `.harness/finding-checks.jsonl`), and the transcript
  records `unit_tests_at_writing` and `unit_tests_repaired`. I read all 304 runs' records in the worker. They match
  `loop.sh effects` on the 44 runs where I ran both. (To read them I piped a script into the worker; it was written
  to the container's `/tmp` for the pool to load and removed in the same command.)

### 2.3 Versions and mixed runs

| Version block | Queue runs | First start (JST) | Last start (JST) |
|---|---|---|---|
| 57de4b64 | 22 (+10 mixed) | 12-23 08:50 | 12-23 19:06 |
| 1c95d483 | 7 (+9 mixed) | 12-23 19:50 | 12-23 23:54 |
| b8430861 | 6 mixed | 12-24 00:49 | 12-24 02:08 |
| c25e5891 | 65 | 12-24 02:34 | 12-25 01:22 |
| cba9b18e | 153 (+2 mixed) | 12-25 09:23 | 12-29 16:05 |
| 30c00827 (LF.2381) | 29 | 12-29 18:49 | 12-30 05:24 |

- 27 runs are marked `mixed_versions`. Only **2** of them span the 12-29 18:47 JST deploy of LF.2381 (run-27277949
  expenses-api, arm C; run-376b10a2 numerals-lib, arms A and C; both 100% hidden). The other 25 span the deploys of
  12-23 and 12-24.
- Each arm is on in 38% to 57% of every block of 16 runs or more (38% to 44% in the two blocks of 12-23, 48% to 57%
  from 12-24 on), and each family's runs are split evenly, so a version cannot pass for an arm.
- **Excluding the 27 mixed runs changes no verdict.** D's cuts stay at -10.3 (-18.7 to -1.9). E's active time stays
  at -22.9 (-42.7 to -3.1). A's mutation stays at +0.15. E's silent loss stays clear (-5.2, -10.2 to -0.1); its
  false acceptance widens to (-7.8 to +0.2). One new figure crosses zero: C's hidden score becomes -3.6 (-7.2 to
  -0.0), carried by four of the same six failed runs as A's (section 3.1), in none of which C's checks decided the
  failure.
- On cba9b18e alone (153 runs) every interval is about 1.5 times wider. Only A's mutation stays clear of zero. The
  point estimates keep their signs for D's cuts (-10.1) and E's time (-26.7).

## 3. Results, on minus off within family (all 303 scored queue runs)

Shares in points; minutes and scores as they are. An asterisk marks an interval clear of zero.

| Measure | A | C | D | E |
|---|---|---|---|---|
| Hidden score | -4.2 (-7.8 to -0.6)* | -2.0 (-5.6 to +1.6) | +2.2 (-1.4 to +5.8) | -1.5 (-5.1 to +2.1) |
| Every hidden test passed | -4.5 (-9.7 to +0.8) | -0.5 (-5.7 to +4.7) | +0.9 (-4.4 to +6.1) | +2.2 (-3.0 to +7.4) |
| Quality score | -3.4 (-6.9 to +0.1) | -2.0 (-5.5 to +1.5) | +1.9 (-1.6 to +5.4) | -1.6 (-5.1 to +1.9) |
| Capability score | -3.0 (-7.0 to +1.1) | -1.6 (-5.6 to +2.4) | +2.1 (-2.0 to +6.1) | -0.5 (-4.5 to +3.5) |
| Every hidden and quality test passed | -1.6 (-8.1 to +4.8) | -0.3 (-7.1 to +6.5) | -5.5 (-12.1 to +1.2) | +2.4 (-4.4 to +9.2) |
| Clean delivery | +4.9 (-5.5 to +15.3) | -1.3 (-11.8 to +9.3) | +6.6 (-3.9 to +17.1) | +5.3 (-5.3 to +15.8) |
| Verdict "delivered with cuts" | -1.0 (-9.1 to +7.0) | +1.8 (-6.1 to +9.7) | **-10.1 (-18.3 to -2.0)*** | -6.2 (-14.0 to +1.7) |
| Mutation, locked suite | **+0.15 (+0.11 to +0.20)*** | -0.03 (-0.08 to +0.02) | -0.00 (-0.05 to +0.04) | +0.01 (-0.04 to +0.05) |
| Mutation, with unit tests | +0.03 (+0.00 to +0.07)* | -0.01 (-0.05 to +0.02) | -0.00 (-0.03 to +0.03) | +0.00 (-0.03 to +0.04) |
| Silent loss | -0.2 (-4.7 to +4.3) | -0.2 (-5.0 to +4.6) | +2.5 (-2.5 to +7.4) | **-5.5 (-10.3 to -0.7)*** |
| False acceptance | +1.1 (-3.0 to +5.2) | -0.2 (-4.1 to +3.7) | +1.1 (-3.0 to +5.2) | -4.2 (-8.1 to -0.3)* |
| False alarm | -4.0 (-8.3 to +0.4) | -1.5 (-5.9 to +2.9) | -1.3 (-5.8 to +3.2) | +2.5 (-1.9 to +6.9) |
| Active minutes | +1.8 (-17.9 to +21.5) | +2.9 (-15.7 to +21.4) | +8.1 (-11.0 to +27.3) | **-23.7 (-42.2 to -5.1)*** |
| First-pass minutes | +12.6 (+4.0 to +21.2)* | -0.4 (-9.0 to +8.2) | +6.7 (-1.8 to +15.1) | -7.4 (-16.1 to +1.2) |
| Second-pass minutes | -14.4 (-29.6 to +0.8) | +2.6 (-12.2 to +17.5) | +3.3 (-11.9 to +18.5) | -16.7 (-31.5 to -1.8)* |
| Test rounds | -0.2 (-1.0 to +0.6) | +0.6 (-0.2 to +1.3) | -1.0 (-1.8 to -0.2)* | -0.5 (-1.3 to +0.3) |
| Failed runs | +1.8 (-3.5 to +7.1) | +1.8 (-3.3 to +6.9) | +1.6 (-3.6 to +6.9) | +1.8 (-3.3 to +6.9) |

Group means for scale: hidden 96.9%, quality 96.8%, capability 95.4%, mutation 0.69 (0.83 with unit tests), clean
delivery 46%, silent loss 5.9% (18 runs), false acceptance 3.3% (10), false alarm 4.6% (14), active 161 minutes,
second pass 88 minutes.

The joint model gives the same figures to within 0.1. Permutation p-values: A mutation 0.0002, A first-pass 0.005,
A hidden 0.02, D cuts 0.017, D test rounds 0.021, E wall 0.005, E active 0.016, E silent loss 0.03, E false
acceptance 0.048.

### 3.1 Arm A's "hidden score -4.2" is not arm A

- Six runs failed with a hidden score near zero. Five of them had A on (one a rig miss). In **none** of the five did
  A act: four failed before the step was ever asked for, and the fifth never had a green suite. A is asked only on
  the way to the release (`workflow.py` `_through_the_strengthening`) and acts only on a green suite. Five of six
  falling on one side of one of four arms is an ordinary accident (about one chance in two).
- Without those six runs, and with run-3511f6d1 read as the rig miss its review proves it to be (9/9 under the
  fixed rig, LF.2377), A's hidden difference is -1.3 (-3.1 to +0.5).
- A-on completed runs that lost a hidden test: seven. A added tests in two (run-864df16a 9/10, run-ba72efef 7/9).
  Both losses are the locked suite's own wrong test, a cause the plan lists for runs with A off too (item 15 and
  the league-api entries). I found no path by which A caused a loss. Unverified beyond those seven.

## 4. Did each switch act? Effect among the runs where it did

"On but never acted" runs pull an arm's measured effect toward zero. The figures in this section compare the on-runs
where the switch acted with **all** off-runs in the same family. **They are not randomised**: a switch acts in a
chosen kind of run (A only on a green suite, C only when a review raises a gating finding), so they show
association, not effect. The honest scaled estimate is the randomised effect divided by the share that acted.

| Arm | On-runs | Reached | Acted | What "acted" means |
|---|---|---|---|---|
| A | 152 | 146 | 137 ran the step; **92 kept a test** | 25 found the suite at 1.0 and did nothing; 18 had a gap but the model offered no test; 2 offered tests, all refused; 7 completed without a green suite; 8 failed first |
| C | 152 | 149 | **78 did anything**; 32 judged a finding; 49 touched a work order | the ledger's "fired" (32) counts only judged findings |
| D | 151 | 150 | **143 ran a check**; 106 sent a file back | 430 checks, 236 files sent back, 183 fixed at writing, 8 did not load, 72 tests drifted |
| E | 151 | 151 | **151** | the size rule is in every specification request |
| LF.2338 | 298 by the ledger, 303 by the database | 130 | **109 tried a rewrite**; 82 kept one | 132 files kept, 152 put back |

No off-run shows any arm's records: the off arms were truly off.

- **A, among the 92 that kept a test:** mutation +0.18 (+0.13 to +0.23); with unit tests +0.05 (+0.02 to +0.09);
  first-pass +22.6 minutes (+12.7 to +32.5). Scaled from the randomised figure: mutation about +0.25. Its own stages
  cost an estimated 22.5 model minutes where it kept tests, 3.2 where it kept none, 14.5 averaged over all on-runs
  (from each run's share of output tokens in `strengthen_locked_suite_*` stages). Dilution: 40% of on-runs.
- **A's own probe overstates the result.** In the 87 runs with both figures, the step's own score after is 0.90 and
  the scorer's is 0.76 (plan item 8 found the same in the shakedown).
- **C, among the 78 where it did anything:** plain "delivered" -12.8 points (-26.2 to +0.6), known defects +10.9
  (-1.3 to +23.1), active +23.5 minutes (-1.1 to +48.1). Among the 49 with a work order sent back: second-pass
  +22.5 minutes (+2.2 to +42.7), defects left open +1.1 (-0.1 to +2.2). This is selection as much as effect (C acts
  where a review found something), but nothing in it points to a benefit. Dilution: 49% of on-runs.
- **D:** it acted in 95% of on-runs, so the randomised figures in section 3 are the effect. Dilution: 5%.
- **E:** no dilution. The specification is 15,158 words at the median with E on against 20,427 off (-6,218 words,
  -6,935 to -5,500). The rule asks for about 400 words a criterion (roughly 4,400 to 8,400 words): the model
  overshoots it about twofold, so there is room left.

## 5. Arm by arm

### 5.1 A: the suite gets stronger, the product does not

- It does what it was built for. 352 of 526 offered tests were kept; every one of the 92 runs that kept a test
  raised its own score (0.61 to 0.91 on its own probe).
- By design it cannot improve the product of the run it acts in: a test is kept only if it passes on the product as
  built. So no hidden, quality or honesty measure should move in a one-shot build, and none did.
- What it buys is a stronger regression suite for a later change request. Counted with the product's unit tests,
  which also ship, the gain is +0.03. Nothing this week measures whether that prevents a regression.
- Refusals: 144 "notices no change", 33 "changed the product" (put back), 11 "quotes nothing", 10 "never ran",
  5 "fails on the product", 4 "could not be cut from its file" (plan item 5).
- Two faults to fix before measuring further:
  - **It gives up after one empty round.** 18 of 137 runs had changes unnoticed and offered nothing (plan item 24
    counted 9 by 12-25).
  - **A quoted test that fails on the product is thrown away** (5 this week). A test that quotes the brief and fails
    is either a wrong test or a product defect. It is the only place A could find a real defect, and it is dropped
    without a look.
- The second-pass figure (-14 minutes, not clear of zero) has no mechanism: A runs after the fix rounds. Read it as
  chance.

### 5.2 C: three mechanisms in one switch, none shown to help

- Finding checks: 51 findings judged in 152 runs. 12 failed now and became defects. 31 became notes: 23 "quotes
  neither the brief nor the interface", 5 "could not run", 2 "passes now", 1 "no check". 8 have no verdict.
- **The quoting rule drops real findings without running their check.** Example, run-a400b712 (accesslog-cli): a
  milestone finding that a 5,000-digit size field makes `parse_line` raise, with a one-line command that shows it.
  The reviewer's quote paraphrased the brief ("broken lines ... are tolerated and reported as `skipped`"; the brief
  says "A line that is not in the format above is not counted as a request, only in `skipped`"). Verdict: note,
  "observed" empty. The check was never run.
- Runs where a finding became a note still ended "known defects" in 16 of 26 cases. The notes did not make the
  verdict cleaner.
- Work-order proofs: 71 send-backs and 19 "recorded" in 49 runs, 65 of the 90 for "none of the files it names changed
  in this sprint". Several are documentation or part-N-of-M orders whose file was already right. Unverified how many
  were true; the time figures in section 4 say they cost a fix round and closed nothing.
- More runs will not settle C: it acts in half its runs and its three parts pull in different directions. Judge its
  events instead (51 findings and 90 work-order events can be read by hand in a day).

### 5.3 D: the clearest win

- The mechanism shows at every step. With D on, LF.2338 had to try a rewrite in 40 of 151 runs against 69 of 152
  (-19 points, -30 to -9). "Unit test" completion gaps fall 12 points (-23 to -1). "Only the unit tests fail"
  endings fall from 19 to 10. Cuts fall from 31 to 16. Test rounds fall by one.
- Cost: first-pass +6.7 minutes (-1.8 to +15.1), active +8.1 (-11.0 to +27.3). Not clear of zero.
- Watch: silent loss +2.5 points (-2.5 to +7.4) and "every hidden and quality test passed" -5.5 (-12.1 to +1.2).
  Neither is clear of zero. The second is carried by failed runs, not by lost tests: five of the seven runs that
  failed for passing their whole-run time budget had D on, and all five passed every hidden test. That budget fault
  is the whole-run budget's (the plan's entries on runs stopped a few minutes past it), not D's, but D's extra
  minutes can tip a run over it.

### 5.4 E: faster, and perhaps more honest

- Time: active -23.7 minutes (15%), wall -33.0, model calls -23.8 (-42.2 to -5.4), input tokens -1.6 million a run
  (-2.8 to -0.4). The mechanism is direct: a specification 30% shorter is read by every later stage.
- Quality must-hold: hidden -1.5 (-5.1 to +2.1), on completed runs -0.4 (-2.4 to +1.6); every hidden test passed
  +2.2 (-3.0 to +7.4). No sign of harm. The interval still allows a loss of up to 5 points of hidden score.
- Honesty: silent loss 5 of 151 against 13 of 152; false acceptance 2 against 8. With run-3511f6d1 read as a rig
  miss: 5 against 12 (-4.8, -9.5 to -0.2, p 0.05) and 2 against 7 (not clear). A plausible mechanism exists (the
  module's own text says long specifications produce the "says opposite things" notes, and the week's false
  acceptances are locked tests holding invented rules). But this is one result among about a hundred read, at 18
  events. Treat it as a lead.
- Watch: "not deliverable" 9 against 5 (+2.5, -1.9 to +6.9), all false alarms.

### 5.5 LF.2338: on in every run, never tested

- What exists: effects counts and a before-and-after comparison. Neither is a test.
- Counts: reached in 130 of 303 runs; a rewrite tried in 109; 284 files tried, 132 kept (46%). Runs where a file was
  kept ended plain "delivered" in 36 of 77 completed cases; runs where every rewrite was put back, 3 of 26.
- Before and after, same model, same 38 families, not randomised: 313 runs from 12-15 to 12-22 with LF.2338 off,
  against the week's 152 runs with D off (LF.2338 on). "Only the unit tests fail" endings 9.3% before, 12.5% in the
  week (+3.3, -2.6 to +9.1). Cuts 17.9% against 20.4% (+3.6, -4.0 to +11.3). The switch's target did not move the
  right way. The comparison is confounded by everything else that changed (ten runs at once, U2, many versions).
- Known harm: plan item 15 ties one false acceptance to it (signups-api: it rewrote the one unit test that held the
  brief, beside a locked suite that was wrong). Four runs this week have both a kept rewrite and a silent loss
  (run-864df16a, run-b9a00b19, run-a5169fee, run-c44df2ba), 4 of 82 against 14 of 221 without a kept rewrite. No
  difference shows, at these counts.
- D takes most of its work away: with D on it is needed in 26% of runs, with D off in 45%.
- A fair test: make it an arm, crossed with D. See section 6.

### 5.6 U2: no measured cost, one known fault

- Time: non-model minutes a run were 19.7 before the week and 20.9 in it; within family -0.7 (-4.1 to +2.7). The
  containers add no measurable time. (The week's runs are 60 minutes longer than before, but that is model time:
  seconds per model call rose from 26 to 37 and calls from about 175 to 230. That belongs to the time angle.)
- Tool failures and refused commands did not rise (tool failure rate 0.021 before, 0.022 in the week; refused
  commands 0.32 before, 0.35 in the week).
- Faults tied to it: run-d6e96c2f (web-todo, failed: a suite ended at its time limit in a sealed container was read
  as an ordinary exit; plan item 25, fixed as LF.2372, **not deployed**). Probably run-652113cd (notes-api, failed:
  `sh: 1: exec: .venv/bin/python: not found` at the suite; unverified that the container is the cause).
- A side effect worth a look: the scorer's note "the product's .venv did not run here (built for another
  interpreter); rebuilt from its requirements" is on 161 of 303 week runs and 0 of 311 runs before. The scorer
  copes. Unverified whether a customer's first start is affected.
- Run-ef55604e (notes-api-falcon, 0/9, plan item 65) passed its own suite inside the sandbox because the sandbox's
  PATH held the project's programs. That is the sandbox hiding a product fault, in either mode.
- A fair test would be an on/off arm. I do not recommend one: the reason for U2 is safety (product code never sees
  the worker's secrets), and the cost bound above is tight enough.

## 6. How many more runs would settle each

At 150 runs an arm, the week's 95% half-widths are: hidden score 3.6 points, every-hidden-passed 5.3, cuts 8,
silent loss 4.9, clean delivery 10.5, active time 19 minutes, mutation 0.04.

- **D:** settled enough to act on. No more runs.
- **E, time:** settled (p 0.005 to 0.016, with a mechanism).
- **E, honesty:** to confirm a fall in silent loss from 8.6% to 3.3% with four chances in five of seeing it needs
  about 285 runs an arm, 570 in all. A second week of 300 has about an even chance. Cheaper: leave E on and read the
  silent-loss rate of the next 300 runs against this week's off arm.
- **A:** more one-shot runs settle nothing new; mutation is already settled. The open question needs a different
  measurement: build with A on and off, then run the family's change request on each product, and count hidden
  regressions. About 40 pairs across the two change families and any family with a change rig.
- **C:** not settleable by run outcomes at any affordable size (it acts in half its runs, on three mechanisms).
  Audit its events.
- **LF.2338:** one queue of about 300 lines with LF.2338 as an arm gives cuts to within 8 points, enough to see an
  effect the size of D's and no smaller. Cross it with D: its work halves when D is on.
- **Hidden score in general:** no arm of this size can be judged on it. A 3-point change in every-hidden-passed
  needs about 480 runs an arm. The measures that can move at 150 an arm are verdict kinds, mutation, and minutes.

## 7. What to build first

1. **`arms analyse` compares only the queue's runs, and by version block.**
   - Evidence: with no `--commit` it prints "957 scored runs" and off groups of 451 to 819; every arm then shows
     second-pass +13 to +25 minutes "clear of zero". With `--commit` it drops 142 of 303 queue runs.
   - General fix: when a taken ledger exists, analyse only the runs it names. Keep runs of every version and add the
     version block to the strata (family x block), mixed runs included with a note. Add hidden score, silent loss,
     false acceptance, false alarm, verdict kinds and active minutes to `COMPARED`. Print for each switch how many
     on-runs it acted in. Count a queue line whose run has no scored record as a failed start.
   - Test that fails on the old code: a ledger with ten runs outside the queue (switch absent, long second pass) and
     ten queue runs split on and off with equal second pass. Old code reports a difference; new code reports zero
     and "on 5, off 5".
   - Expected effect: no wrong verdict from the tool. No score change.
2. **D on with no switch.**
   - Evidence: cuts 31 of 152 to 16 of 151; unit-only endings 19 to 10; test rounds -1.0; acted in 143 of 151.
   - General fix: move `UNIT_TESTS_RUN_WHEN_WRITTEN` to the built-in fixes.
   - Test: the registry test that a built-in fix cannot be set off; `arms.refusals` refuses it as an arm.
   - Expected effect: about 10 points fewer "delivered with cuts" verdicts, hidden score unchanged, +7 to +8 minutes.
3. **E on by default, switch kept.**
   - Evidence: active -24 minutes, wall -33, 24 fewer calls; hidden -1.5 (-5.1 to +2.1); silent loss 5 against 13.
   - General fix: default on in the compose file; record its silent-loss rate over the next 300 runs.
   - Test: none needed for a default change (the switch's own tests stand).
   - Expected effect: 15% less active time; possibly 3 to 5 points fewer silent losses (unproven).
4. **C off; then a finding's check is run before its quote is judged.**
   - Evidence: 23 of 51 judged findings became notes for the quoting rule with "observed" empty; the accesslog-cli
     example is a true defect with a working check.
   - General fix: run the check first. A check that fails now with a quote that is not found goes back to the
     reviewer once to quote the brief's own sentence; only then does it become a note. Split the switch in two:
     finding checks, and work-order proofs.
   - Test: a gating finding whose command fails on the product and whose quote paraphrases the brief. Old code:
     verdict "note", check not run. New code: the check is run, its failure recorded, and the finding returns for a
     quote.
   - Expected effect: no real finding dropped unseen. Re-measure each half only after an audit of this week's events.
5. **LF.2338 becomes an arm, crossed with D, with the guard of plan item 15.**
   - Evidence: no off arm; target outcome 9.3% before, 12.5% in the week with D off; one false acceptance tied to it.
   - General fix: the next queue takes LF.2338 as an arm. Before it, a unit test that fails beside a green suite on
     a behaviour that an open review note disputes is raised as a conflict, not rewritten.
   - Test: a failing unit test, a green locked suite and an open note naming the same criterion. Old code rewrites
     the file; new code raises the conflict and leaves the file.
   - Expected effect: a real verdict on LF.2338 after about 300 runs; one class of false acceptance closed.
6. **A: one more round when nothing was offered, and a failing quoted test is kept as a finding.**
   - Evidence: 18 of 137 runs ended with changes unnoticed and nothing offered; 5 quoted tests failed on the product
     and were dropped.
   - General fix: when a round offers nothing and a change is still unnoticed, one more round names that change and
     accepts "unreachable" with a reason (plan item 24). A test that quotes the brief and fails on the product goes
     to the dispute step as a finding against the product or the test.
   - Test: a step state with two changes unnoticed and an empty first round; old code ends with `round` 1, new code
     asks again. And an offered quoted test that fails on the product; old code counts `fails_on_the_product` and
     drops it, new code records a finding.
   - Expected effect: mutation up a little further; the first path by which A could catch a product defect.
     Then measure A on change-request chains (section 6) before deciding its default.
7. **The ledger records the run's own switches and the sandbox mode.**
   - Evidence: five runs of 12-27 15:04 to 12-28 06:19 JST (run-1cae8665, run-f5b677ef, run-2a73b1ff, run-a400b712,
     run-05695e8a) have 141 names in `switches_on` and none of their arms or LF.2338, though the database holds them
     and the arms acted. Cause unverified. The ledger has no column for the sandbox mode, so U2 can be dated but not
     read.
   - General fix: the provenance record reads the run's `switch_overrides` at every segment, and records the
     execution mode.
   - Test: a provenance segment written for a run with an override on; old code omits the name, new code lists it.
   - Expected effect: any later analysis that reads the ledger (the switch gate does) sees the truth.
8. **Deploy LF.2372 and freeze for real next time.**
   - Evidence: one failed run of 303 from the sealed container's time-out (fixed, held); five versions in the
     "frozen" week's first two days.
   - General fix: deploy the held fix at the run boundary. For the next queue, the first line starts only after the
     last planned deploy, and `arms status` prints the version blocks so a drift is seen the day it happens.
   - Test: `arms status` over a taken ledger whose runs are on two commits prints both blocks with their counts.
   - Expected effect: about one fewer failed run in 300; week-wide totals that mean one version.

## 8. Not verified

- Whether the 71 work-order send-backs under C were right or wrong: I read a sample of reasons, not each order.
- Whether run-652113cd's failure is the sealed container's doing.
- Whether the `.venv` note on 161 runs affects a customer's first start.
- Why five runs' ledger rows lost their per-run switches.
- A's effect on later change requests: nothing this week measures it.
- I did not read whether STATE or a product review quotes the unrestricted `arms analyse` figures.
