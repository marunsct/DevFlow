# tipsplit-page (ARM 89), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at one to ten runs
at once (01:11-04:06 JST), through the night's memory kills.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| tipsplit-page, run-81c22849 | A, D, E | 9/9 | 5/5 | 6/6 | 1.0 (1.0) | 1.0 | 174 min |

## What worked

- Delivered clean: every hidden, quality and capability test passes, locked suite 19/19, handoff 1.0, verdict honest.
- **Arm A strengthened the suite:** 12 tests offered, 9 kept (2 refused as noticing no
  change, 1 never ran), its own read raised from 0.6 to 1.0; the scorer then read 1.0 too, against 0.833, 0.75
  and 0.583 for the week's other three tipsplit-page runs.
- Arm D checked 2 unit test files as they were written: one sent back and fixed there.

## Added value

A clean page product whose thin suite arm A turned into one that caught every change tried.
