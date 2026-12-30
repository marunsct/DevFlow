# csvsum-cli (Measure run 2, queue line 29), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: the two-rounds stop on, LF.2338 off.
Ran 03:42 to about 05:20 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-f86917e7 | 9/9 | 6/6 | 6/6 | 0.75 (1.0), 12 of 13 | 1.0 | delivered with known defects, honest | 99 min (58 / 41) | 4 | 1 / 1 / 0 |

## What happened

- Full marks, with a 21-test locked suite all green, 1 defect raised and fixed, and no fix reverted. The unit tests catch
  every mutation the harness tried.
- 41 of 99 minutes were waits for the shared model, the largest share among the recent small runs. Six runs were in
  flight. The tool failure rate was 0.037, against a mean of 0.022.

## Features to improve

- None specific to this run.
