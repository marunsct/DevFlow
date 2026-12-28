# pantry-api (ARM 288), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 16:08 to 20:23
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| pantry-api, run-e0f556ec | E | 10/10 | 6/6 | 9/9 | 0.75 (0.75) | 1.0 | delivered with known defects | 254 min |

## What happened

- The product passes every hidden, quality and capability test.
- The sprint was re-planned once and still could not be accepted, so it escalated (DR-14). The escalation left open
  two major code review findings on how `main.py` refuses bad request bodies, and one on the project's own tests.
  The hidden refusal tests pass.
- 3 locked tests were reclassified under dispute: AC-3 change and delete, AC-6 per-place summary, and AC-8 restart.
- 3 unit tests that failed at release, while the locked suite passed in full, were set aside as skipped. They were
  not raised as defects. LF.2338 read "not reached".
- The scorer flags four regressions: defects left open (7 against a 5-run mean of 1.2), the tool failure rate (6.1%),
  the identical call rate, and one reverted fix.

## Filed

Nothing new.
