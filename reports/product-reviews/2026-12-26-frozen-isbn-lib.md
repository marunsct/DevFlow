# isbn-lib (ARM 266), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 16:40 to 17:41
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-2fd6b449 | A, C, D | 9/9 | 6/6 | 7/7 | 1.0 over 12 (1.0) | 1.0 | delivered_with_cuts | 60.5 min |

## What worked

- Full marks on every hidden set in an hour, and the suite's own mutation read was 1.0 over 12 conclusive changes.
- Arm D (LF.2349) fired: the one test file checked as it was written was sent back and fixed at writing.

## What did not

- The verdict was "delivered with cuts": the locked suite ended 112 passed, 1 failed, and one case was reclassified under
  dispute (`test_ac4_to_isbn10_raises_for_non_978_isbn13_prefix[972 ...]`). The hidden, quality and capability sets found
  nothing missing.
- Six defects were left open (5-run mean 1.8). None cost a hidden test.
- Arm A was on but LF.2347 was not reached.
