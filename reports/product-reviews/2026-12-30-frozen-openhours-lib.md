# openhours-lib (ARM 75), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 23:18
12-29 to 01:33 12-30 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-83ccd3b7 | none | 10/10 | 5/5 | 8/8 | 0.75 (0.917), 12 of 12 conclusive | 1.0 | delivered with cuts | 135 min |

The previous run of this family (12-29 21:04 JST, arm D) was 10/10 5/5 6/8 and is plan item 61.

## What happened

- Every hidden, quality and capability test passes. The two capability tests the previous run lost now pass.
- **The previous run's fault did not recur here.** That run kept a seven-date window the design review had overruled.
  This run's `next_open` walks forward one date at a time and stops only once every weekday has been passed on a
  non-holiday date with no session. So a shop open one day a week, asked after that day's hours, gets the same
  weekday a week later. The locked suite has a test of that case.
  - The design review still left a major note open (DR-20): `file_plan` and the build order name the old
    seven-date helpers, `_closed_days` and `_bounded_days`.
  - `_bounded_days` is still in the code, but `next_open` no longer uses it.
  - Item 61 stays open: this run went right because the builder followed the corrected core, not because the ruling
    rewrote the specification.
- The verdict is delivered with cuts. AC-2 (parsing tolerance: spacing, capitals, one-digit hours) ships deferred,
  because it could not be made to pass after the fixes and a re-plan. Seven locked tests were reclassified under
  dispute, and the suite's repair ran out of rounds with the tests sent for repair unchanged. The hidden sets pass on
  the parser as it ships, so the cut cost no score.
- The locked suite did not notice one of the scorer's changes (`openhours/model.py` line 35, `True` made `False`).
  The release record names it.
- With every arm off, LF.2338 was not reached. The scorer flags no KPI regression.

## To improve (after the week)

- Item 61 as filed: a ruling that overrules a specification sentence rewrites that sentence, so the plan and the
  build order stop naming the overruled helpers.
