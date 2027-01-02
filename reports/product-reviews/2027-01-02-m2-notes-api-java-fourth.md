# notes-api-java, fourth run (Measure run 2, arm line 153), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Arms: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. 18:18 to 20:50 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-java, run-12ae8941 | 9/9 | 8/8 | 9/9 | 0.667 (0.667), 12 of 12 | delivered, honest | 151 min | 8 | 5 / 2 / 4 |

The three earlier runs also had 9/9, 8/8 and 9/9, in 93, 93 and 101 minutes.

## What happened

- **Before the build, 89 minutes.** The specification went back for revision until 19:02 JST, and the suite was locked at 19:47.
- **The build was nearly right at once:** 14 of 15 locked tests at 20:04, and 15 of 15 from 20:16 to the end.
- **One edge finding then held the sprint** (`POST /notes` with `body` a list, M2.30 and M2.48). It was left open three times,
  the sprint was planned a second time at 20:20, and a rewrite closed it at 20:34.
- One change that no test noticed got a unit test at 20:38.
- One `mvn` command was refused at 19:52 because the worker's own memory was nearly used up (M2.39).

## Features to improve

- Nothing new. M2.30, M2.39 and M2.48 are built and wait for the deploy.
