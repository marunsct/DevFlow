# fullstack-reading-list, 2026-12-22 (second run)

run-23d853c3, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 09:01 JST, 221 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 5/5 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 30 locked tests pass. The locked suite caught 8 of 12
conclusive deliberate changes (0.67). The first run of this family, which stored an empty author as null, was judged not
deliverable; this one is not.

## What did not

- Fourteen defects raised and thirteen left open at the end, the largest open count of the stretch.
- Six escalations stayed open: a [major] rate limit the brief never names was written into the specification, which
  contradicted itself on the request body and on whether the container files are built or deferred, and a code review's
  major finding had one fix pass that was not reviewed again.
- The longest run of the morning (221 minutes) for the same hidden result as runs of 70 to 90 minutes.
- Open points of the brief (duplicate titles, page order, whether the author can be changed) were settled by assumption.

## Added value

A working reading list that passes everything the harness measures while carrying thirteen unresolved defects: the
delivery notes list them, but a reader who looks only at the pass counts would not know.
