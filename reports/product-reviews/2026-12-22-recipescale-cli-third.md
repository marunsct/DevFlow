# recipescale-cli, 2026-12-22 (third run)

run-534fae84, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 16:18 JST, 71 active minutes (wall 73). Paused
for the 15:09 deploy (marked mixed versions).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 4/4 | all present | none |

## What worked

Every hidden and quality test passes, and the locked suite caught every deliberate change (1.0).

## What did not

- Verdict "delivered with known defects". A milestone review's [major] finding was recorded as minor and stayed open:
  AC-4's "no traceback" promise does not hold for one kind of malformed first line. This kind of finding (raised major,
  recorded minor, still open at release) appeared in 19 of 300 runs this week. The release hold for open findings (on
  since 12-09) holds once, and the extra pass did not settle them.
- One locked test (standard library only) was reclassified under dispute.

## Added value

A fast, correct tool with a strong suite. A malformed-input path is still not fully covered.
