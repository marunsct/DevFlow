# isbn-lib (ARM 111), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at four to ten runs
at once (22:49 12-24 to 03:01 12-25 JST), through the night's memory kills.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| isbn-lib, run-ae13b9f3 | C | 9/9 | 6/6 | 7/7 | 0.917 (0.917) | 1.0 | 251 min |

## What worked

- Full marks on every hidden set, handoff 1.0, verdict honest (delivered with known defects).
- Mutation 0.917: one change of 12 went unnoticed (`isbn.py` line 102, `False` made `True`).

## What did not

- One locked test still failed at release (24 passed, 1 failed), so the run shipped with a known defect the hidden
  tests did not find.
- An escalation (DR-12) left three findings open, two of them code-review majors fixed once and not reviewed again
  (the README, and the unit suite's wrong reference values).

## Added value

A correct library that came through the night's memory kills.
