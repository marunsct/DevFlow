# pantry-api, third run (Measure run 2, arm line 115), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. 03:54 to 05:27 JST, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| pantry-api, run-403f52ab | 10/10 | 6/6 | 9/9 | 0.75 (0.917), 12 of 13 | delivered, honest | 93 min | 4 | 2 / 2 / 0 |

Earlier runs on this version: 10/10 in 90 and 64 minutes, with capability 8/9 and 9/9.

## What happened

- All 28 locked tests passed on the first build, at 05:14 JST. The build, its tests and two fixes took 14 minutes.
- Both defects were fixed the first time: a request at the edge of the interface contract, and a deliberate change no unit
  test noticed. No dispute, no hold at release.
- The time went before the build. The specification was sent back twice, about 26 minutes. The lead's plan was rejected twice,
  and not accepted the third time, because no work order listed the locked suite's `test_api.py`, about 15 minutes (M2.34).

## Features to improve

- M2.34: about 15 of the 93 minutes.
