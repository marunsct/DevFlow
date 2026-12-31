# tipsplit-page and isbn-lib (Measure run 2, queue lines 63 and 61), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. tipsplit-page: both arms
on, 06:52-07:4x JST. isbn-lib: LF.2338 on, the two-rounds stop off, 06:21-07:4x JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| tipsplit-page, run-c0e5c61f | 9/9 | 5/5 | 6/6 | - (none reported) | delivered, honest | 49 min | 3 | 1 / 0 / 1 |
| isbn-lib, run-162175f5 | 9/9 | 6/6 | 7/7 | 1.0 (1.0), 12 of 12 | delivered, honest | 67 min | 2 | 0 / 0 / 0 |

## What happened

- Both have full marks.
- isbn-lib: no defect raised, and a locked suite of 405 tests that caught every one of 12 mutations. The release was
  held once because the handoff was not ready; the last sprint ran again and fixed it.
- tipsplit-page: delivered in 49 minutes on a locked suite of 8 tests. The score printed no mutation line for this page
  product. `identical_call_rate` 0.052 (mean 0.026) and `tool_failure_rate` 0.035 (mean 0.017) are past their flags.

## Features to improve

- None new.
