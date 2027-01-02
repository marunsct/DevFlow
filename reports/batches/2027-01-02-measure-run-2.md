# Measure run 2: totals, 2026-12-30 to 2027-01-02

One frozen version, 5c8656ca, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. 39 small briefs, four runs each, with two
switches crossed over them (156 runs), and the two medium briefs beside them. Scored by hidden tests only.
**One run is still going** (medium-1 whole, run-e6029407); its line is added when it is scored.

## Result of the 156 small runs

| | As scored | Notes |
|---|---|---|
| Runs with every hidden test passed | 151 (97%) | 152 with the scoring rig corrected for one openhours-lib run |
| Hidden tests passed | 1,444 of 1,468 | of the 24 lost: 10 in one run that failed and delivered nothing, 10 the rig's own fault, 4 in products |
| Quality checks passed | 980 of 996 | of the 16 lost: 6 in the failed run, 6 the rig's own fault, 4 in products |
| Losses the verdict did not mention | 5 runs | 4 real; the fifth was the rig's fault (tasks-api) |
| Active minutes | median 98, 9 of 10 under 179, longest 348 | 15 runs took over three hours |

**The products are nearly always right; the verdict often says they are not.** 149 runs had full hidden and quality marks. Only 77
of them were called "delivered". 48 were "delivered with known defects", 16 "with cuts", 6 "not deliverable", and 2 ended as failed.
Some of those known defects are real faults that no hidden test looks for, so this is an upper limit on wrong verdicts, not a count.

### The losses

| Run | Lost | Cause |
|---|---|---|
| notes-api-change, line 148 | 1 hidden, 1 quality | a delete answers 204 with a body, which breaks the connection (M2.63, built) |
| fullstack-reading-list, line 134 | 2 hidden | the finished count is a bare number with no visible label; locked tests that contradicted the specification made a right page wrong (M2.61) |
| wordstats-cli, line 42 | 1 hidden, 1 quality | `it's` is counted as two words; the locked suite had the same fault, and the unit test that was right was set aside (M2.12) |
| hours-cli, line 132 | 2 quality | 30 February and `--month november` are accepted; the specification took the brief's examples for the whole rule (M2.46) |
| tasks-api, line 49 | nothing | the rig tripped over a database file removed while it looked; 7/7 with the rig fixed (LF.2463) |
| pantry-api, line 136 | everything | one missing `;` in the database schema, so the service never starts; the two-rounds stop ended the run 2 min 40 s after the first test round, with no new plan |
| openhours-lib, line 4 | nothing | the rig could not find the product's shape; 10/10 with the rig fixed (LF.2455) |

## The two switches

Each was on in 78 runs and off in 78. Differences are averaged inside each brief, with a 95% range from resampling the briefs.

| | `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` | `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` |
|---|---|---|
| Runs where it acted | 30 of 78 | 6 of 78 |
| Every hidden test passed, on / off | 78 / 73 | 75 / 76 |
| Active minutes, on minus off | -2 (-15 to +11) | +8 (-5 to +20) |
| Fixing stages, on minus off | +0.2 (-1.1 to +1.6) | +1.5 (+0.3 to +2.9) |
| Defects left open, on minus off | -0.2 (-1.5 to +1.1) | +1.6 (+0.5 to +2.8) |
| Mean mutation score, on / off | 0.630 / 0.628 | 0.618 / 0.640 |

- **The unit-test repair: turn it on.** It cost no time, and no run with it on lost anything. That is not proof that it prevents losses:
  leaving out the two rig faults, five runs with it off lost something against none with it on, which could still be chance
  (p = 0.06), and only the wordstats-cli loss involved a unit test it could have acted on.
- **The two-rounds stop: leave it off.** It was meant to save time and did not. It acted in only six runs, so the extra fixing
  stages and open defects are mostly differences between runs. But it ended pantry-api (line 136) before a new plan could find
  the one-character fault, and all three runs that ended as failed had it on.

## The medium briefs

| | Whole | In chained parts |
|---|---|---|
| medium-1 | 17/17 in all four runs scored so far, 420 to 714 min | no chain finished: best 16/17 after part 2 |
| medium-2 | 20/20 in all four runs, 304 to 731 min | no chain finished: best 19/20 after part 2 |

- One of the four medium-1 runs was started as a chain, but the cut was refused and it was built whole.
- **Whole builds are complete but badly judged:** three of the four medium-2 products were "not deliverable"
  with every hidden test passing.
- **Chains stop on the verdict, not the product.** Parts that passed their own locked tests were called not deliverable, and the next
  part never started. The Fix batch changes that verdict; `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART` is built and off until measured.

## Recurring notes, totalled over the 156 runs

| Note | Total |
|---|---|
| Deliberate changes noticed by the locked suite | median 0.625; under 0.5 in 31 of 153 runs, 1.0 in 16 |
| The same with the unit tests | median 0.833; under 0.5 in 10 |
| Weakest briefs by locked suite (mean) | bookmarks-py 0.27, guestbook 0.29, tasks-api-change 0.33, roombook 0.35 |
| Time after the first build pass | 9,870 min, against 6,761 min for the first pass |
| Time waiting for the shared model | 7,627 of 17,554 active min (43%) |
| Fixer visits | 1,244, of which 116 wrote nothing; 50 fixes were put back |
| Commands refused | 62 |
| Repeated identical calls | median 1.4% of calls, worst run 20% |
| Input read from the cache | median 73% |
| Invalid tool calls | none |

**Most time goes on fixing products that were already right or nearly right**, so the Fix batch is aimed at false findings, wrong
locked tests and verdicts. Its 63 entries, each with its evidence, are in `docs/archive/plans/measure-run-2-filed.md`.

## What follows

1. Deploy the Fix batch (LF.2466 to LF.2563) with the cache changes (LF.2456 to LF.2462).
2. Turn on the unit-test repair; leave the two-rounds stop off.
3. Measure again on the new version: the share of fully right products called "delivered" (77 of 149 here), the time after the first
   pass, and the unmentioned losses (4 of 156 here).
