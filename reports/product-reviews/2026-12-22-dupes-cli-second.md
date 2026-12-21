# dupes-cli, 2026-12-22 (second run)

run-c419194e, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 07:38 JST, 93 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 43 locked tests pass. The locked suite caught 6 of 12
conclusive deliberate changes (0.5).

## What did not

- The specification contradicted itself repeatedly: one design-review finding was settled and six escalations stayed open
  (unit test imports, the grouping function, the minimum-size option, thousands separators, where scanning starts), and a
  [major] one for an audit log the brief never names.
- One locked test was set aside as disputed (standard output carrying only the JSON document). Both defects raised stayed
  open.

## Added value

A working duplicate finder with a large locked suite. The count of open contradictions in its specification is the highest
of the day's CLI runs, yet none of them cost a hidden test: they are visible only in the run's records.
