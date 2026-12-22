# notes-api-go, 2026-12-22 (third run)

run-52d8039c, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:25 JST, 96 active minutes (wall 96), not
mixed.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes. Both defects raised were closed, and the run took under 100 minutes.

## What did not

- Verdict "delivered with known defects". The milestone review found a real product defect and it stayed open: `parseID`
  accepts a leading `+` (as `strconv.ParseInt` does), so `GET /notes/+1` answers note 1 instead of 404. The
  specification lists a leading `+` as a 404 case, but no locked or unit test sends one.
- The locked suite caught 6 of 12 deliberate changes (0.5), or 8 of 12 with the unit tests included (0.67).
- The 405 lines of the interface contract are not called by any locked test.

## Added value

A fast, mostly clean delivery. The one known defect sits at the edge of id parsing, the same edge other notes-api runs
leave untested.
