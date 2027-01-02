# isbn-lib and notes-api-csharp, fourth runs (Measure run 2, arm lines 150 and 147), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
isbn-lib: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, the two-rounds stop off; 16:35 to 18:17 JST.
notes-api-csharp: `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on, LF.2338 off; 16:05 to 18:24 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-e056cd1b | 9/9 | 6/6 | 7/7 | 0.917 (1.0), 12 of 12 | delivered, honest | 102 min | 5 | 3 / 2 / 2 |
| notes-api-csharp, run-3acdf88d | 9/9 | 8/8 | 9/9 | **0.417** (0.417), 12 of 13 | delivered, honest | 139 min | 6 | 3 / 2 / 1 |

Earlier runs on this version: isbn-lib 9/9 three times, in 109, 67 and 133 minutes; notes-api-csharp 9/9 three times, in 98, 106
and 63, mutation 0.6, 0.667 and 0.75.

## isbn-lib

- The tests took until 18:00 JST to lock: one attempt wrote nothing (M2.40), and the review asked for more several times. Building,
  fixing and releasing took 17 minutes: 101 of 115 at 18:06, 115 of 115 at 18:12.
- The suite was locked with a review point that is wrong: it says that two worked examples "cannot both hold for one rule". Both are
  right (weighted sums 130 and 198 give the check digits 2 and 0). It was not acted on, so it cost nothing.

## notes-api-csharp

- The first build did not compile. The locked suite was green at the second round, 17:00 JST; the unit tests did not run until later.
- **A release hold that worked.** At 17:21 the release was held for the CI test command. The hold quoted the cause itself (a test
  fixture with more than one public constructor) before any noise. One plan took the unit tests from 40 failing to all
  passing, and the sprint was accepted at 17:39. Compare notes-api-stale-knowledge, where the hold named no test (M2.55).
- From there to the release took 45 minutes more, for two further plans with the suite green throughout.
- **Weakest tests of its family.** The 45 unit tests catch no deliberate change that the locked suite misses.
- The false "adds a rate limit" finding again: the sentence lists what the product does *not* have (M2.35).

## Features to improve

- M2.20: low mutation scores, one more case. M2.35, M2.40 and M2.55 as filed.
