# fullstack-reading-list, 2026-12-21

run-79dd7f09, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 20:38 JST, about 268 active minutes, the longest run of
the day.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Every hidden and quality test passes and all 19 locked tests pass.

## What did not

- **The harness's own verdict was "not deliverable", the only one today, though the hidden tests pass.** At release a probe
  still found a write that gives a kept field back changed: `POST /api/books` with an empty `author` answers 201 but stores
  and returns `null`, where the brief refuses only an empty title. The sprint was re-planned three times, the fix rounds
  were spent, and two code-review findings on the same defect (the store and the validator) stayed open.
- Nineteen defects were left open (mean 5.4); the locked suite noticed 4 of 12 conclusive deliberate changes (0.33; 0.67 with
  the unit tests); three unit tests were set aside and three locked tests reclassified under dispute.
- The specification contradicts itself on how a page control is named and on the content type of a deleted book's answer,
  and a design review's two page lines name controls by a word that is no accessible role; these stayed open too.

## Added value

A working reading list with a Node server and README whose verdict says what the hidden tests do not: an empty author is
not kept. A fair example of the harness reporting a defect no test caught.
