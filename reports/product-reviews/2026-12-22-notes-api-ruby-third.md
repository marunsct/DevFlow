# notes-api-ruby, 2026-12-22 (third run)

run-2136e1c7, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, LF.2338 off (started before it was on for every run).
Finished 18:04 JST, 130 active minutes (wall 134).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Verdict "delivered", with every hidden and quality test passing and a complete handoff.

## What did not

- 13 defects were raised and 9 left open, against a recent mean of 2. One fix was reverted.
- The design review escalated six "opposite things" findings. Each one is the same rule (the request-body rule, the
  temp-file write) restated in two sections, not a contradiction. The review spent rounds on repetition.
- The locked suite caught 5 of 12 deliberate changes (0.42). One locked test on restart data was reclassified under
  dispute.
- 8 lines of the interface contract went unchecked at release:
  - parameterised routes;
  - `start.sh`, which the testing role may not run.

## Added value

A correct service, but many open defects and a design review that reads repetition as conflict. Plan item 3 (a finding
closes on a failing check) targets exactly this kind of finding.
