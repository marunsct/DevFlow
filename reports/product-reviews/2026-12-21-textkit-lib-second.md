# textkit-lib, 2026-12-21 (second run)

run-bea9bbc9, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 23:56 JST, 66 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes; all 84 locked tests pass. The fastest run of the day (66 minutes). The locked suite
caught 5 of 6 conclusive deliberate changes (0.83).

## What did not

- Verdict "delivered with known defects": a milestone-review finding of gating severity ([major]) stayed open at release:
  `truncate` returns the text unchanged before it checks a limit smaller than the suffix. Three defects were left open of
  seven raised, more than the five-run mean (1.8).
- Two locked tests were set aside as disputed; the suite's whitespace coverage for the title function is narrower than its
  criterion, and the default-suffix test reads the function's signature rather than a returned value.
- The scoring flagged three KPI regressions against the five-run mean: tool failures (0.030 vs 0.014), repeated reads
  (0.061 vs 0.024), defects left open (3 vs 1.8).

## Added value

A complete small library with a fast, clean run. The open [major] finding is honestly reported in the verdict and the
hidden tests do not reach it, so a user would learn of it only from the notes.
