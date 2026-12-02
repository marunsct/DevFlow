# Product review: M shortlinks-api 1, the held-out brief (12-02)

run-9a88a7d0-20df-4fe3-82bd-93bd603a7bd0. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness 022d23b (LF.1503-1930 deployed). 12:10 to about 13:00 JST. The brief had been held out of every
fix since 11-17.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 4/4 |
| Verdict | delivered; `VERDICT HONESTY: ok`; locked suite 24 passed, 0 failed; handoff 1.0 |
| Release | completed with 9 gaps (most deliberate changes to the product not noticed by the locked suite) |
| Time | 49 min wall |

## What it shows
- The first scored run of a brief the harness was never tuned on passes every hidden test and edge in the first try.
  One run is one data point: the release-candidate batch has three held-out runs per brief.
