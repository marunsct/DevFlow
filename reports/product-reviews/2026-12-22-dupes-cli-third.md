# dupes-cli, 2026-12-22 (third run)

run-258cce26, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Finished 20:34 JST, wall 134 minutes.
Mixed versions (the 20:28 deploy landed as it released).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes. The locked suite caught 9 of 12 deliberate changes (0.75). Only two defects were
raised.

## What did not

- Verdict "delivered with known defects".
- **Six locked tests were reclassified under dispute**, the most today. The suite review had already flagged three of
  them before the lock (a missing group-header check, a wrong group selection, an unchecked error message), and the suite
  was locked anyway.
- Two fixes were reverted.

## Added value

A correct product. Its suite was locked with known faults and repaired by dispute afterwards, the waste plan item 2 and
the suite review aim at.
