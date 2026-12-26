# notes-api-php (ARM 179), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 14:14 12-26
JST; paused by the RAM guard 14:48 (host near 10 GB from another project's tests), resumed 15:05, finished 15:44.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-php, run-67a107fa | D, E | 9/9 | 8/8 | 9/9 | 0.583 over 12 (0.667) | 1.0 | delivered | 70.7 min |

## What worked

- Full marks on every hidden set and a clean "delivered" verdict, through a pause and a resume; the locked suite ended
  15 passed, 0 failed.
- Arm D (LF.2349) fired: both test files checked as they were written were sent back and fixed at writing.
- LF.2338 fired twice, both rewrites kept.

## What did not

- The suite's own mutation read was 0.583: it missed `&&` made `||` at `src/SqliteNotesStore.php` line 36, among
  others. Arm A was off.
- Tool failures were 0.025 of calls (5-run mean 0.0155). They cost no test.
