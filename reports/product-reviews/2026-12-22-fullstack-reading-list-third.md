# fullstack-reading-list, 2026-12-22 (third run)

run-8d8aed69, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, LF.2338 off. Finished 20:38 JST, wall 198 minutes.
Mixed versions.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes.

## What did not

- Verdict "delivered with known defects", in 198 minutes, the longest run today.
- **The specification added a rate limit and soft delete that the brief never names.** The design review flagged it as
  major, and the escalation left it open.
- **Six locked tests were reclassified under dispute.** AC-1 ships deferred because its locked test "cannot pass whatever
  is built".
- The locked suite caught only 3 of 12 deliberate changes (0.25).
- 14 defects were raised, 9 left open and 1 fix reverted.

## Added value

A correct product built the slow way: a specification larger than the brief, a weak suite with six broken tests, and a
long fix loop. Plan items 2 (strengthen the suite) and 5 (the brief-only reader) both apply.
