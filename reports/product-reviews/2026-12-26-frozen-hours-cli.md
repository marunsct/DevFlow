# hours-cli (ARM 110), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:28 to 14:48
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| hours-cli, run-3ecf9116 | D | 9/9 | 6/6 | 8/8 | 0.917 over 12 (0.917) | 1.0 | delivered_with_known_defects | 80 min (79.2 active) |

## What worked

- Full marks on every hidden set; the locked suite ended 33 passed, 0 failed, and its own mutation read was 0.917 over
  12 conclusive changes, with arm A off.
- Arm D (LF.2349) fired: 3 test files checked as they were written, none failed to load.

## What did not

- Tool failures were 0.025 of calls (5-run mean 0.0058) and identical repeated calls 0.045 (mean 0.0052). They cost no
  test; worth reading in the efficiency review after the week.
