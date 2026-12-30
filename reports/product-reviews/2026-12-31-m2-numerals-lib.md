# numerals-lib (Measure run 2, queue line 38), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. Ran 06:55 to about 07:48 JST,
alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| numerals-lib, run-e368297d | 8/8 | 6/6 | 6/6 | 1.0 (1.0), 12 of 13 | 1.0 | delivered, honest | 43 min (28 / 16) | 2 | 1 / 0 / 1 |

## What happened

- One of the cleanest runs of Measure run 2: delivered outright in 43 active minutes and 2 rounds. The locked suite
  kills every mutation that was conclusive.
- Scoring ran while sandboxes were OOM-killed at 07:51 JST. 12 of 13 changes were conclusive, so the score is not thin.
  Some sandboxes run with a 1 GB cap, so the kills were probably at their own cap; that is not confirmed.

## Features to improve

- None specific to this run.
