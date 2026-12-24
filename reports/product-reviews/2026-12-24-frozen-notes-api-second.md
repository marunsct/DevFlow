# notes-api (second frozen run, ARM 164), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(20:22-21:57 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api, run-0161ba80 | D, E | 9/9 | 8/8 | 9/9 | 0.556 (0.667), 9 conclusive | 94 min |

## What worked

- **Full marks where the first frozen run got nothing.** run-652113cd (arms A and E) failed at 0/9 on the old
  version. This run is on c25e5891, which carries LF.2370, the fix for that loss, and scored 9/9, 8/8 and 9/9 with a
  "delivered" verdict the score agrees with. Handoff scored 1.0, and the locked suite was 13 passed / 0 failed.
- It took 94 active minutes, among the fastest runs of the week.
- Arm D (LF.2349) checked one unit test file as it was written, and the file loaded and passed.

## What did not

- Mutation is 0.556 (0.667 with unit tests) over 9 conclusive changes. Arm A was off.

## Against the other frozen notes-api run

run-652113cd: 0/9 before LF.2370. This run is the first frozen notes-api run on the fixed version, and it passes.
