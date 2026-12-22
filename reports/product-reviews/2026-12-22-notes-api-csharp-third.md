# notes-api-csharp, 2026-12-22 (third run)

run-e71e51d3, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 10:52 JST, 108 active minutes. Started after the
01:49 deploy and finished before the 11:03 one (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 16 locked tests pass. The locked suite caught 7 of 9
conclusive deliberate changes (0.78). The previous run of this family was judged not deliverable (a CI command that failed,
an id gate that accepted `+1`, a wrong README); none of that recurred.

## What did not

- A change of `<` to `>=` in the note store (line 49) went unnoticed: no test holds the product to that comparison.
- One locked test (the list holding every note the test created) was set aside as disputed. Four of seven defects were left
  open.
- Two lines of the interface contract were not checked at release (the replace-both-fields rule on update among them).
- Open points of the brief (list order, id assignment and reuse, an empty body) were settled by assumption.

## Added value

A deliverable C# notes service where the last run of the family was not. The remaining gap is the same as elsewhere in the
family: the suite does not pin the store's comparisons.
