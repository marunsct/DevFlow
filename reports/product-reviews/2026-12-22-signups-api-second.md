# signups-api, 2026-12-22 (second run)

run-357c1c06, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 07:00 JST, 86 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | 0.875 | none |

## What worked

Every hidden and quality test passes and all 32 locked tests pass. The locked suite caught all 12 of 12 conclusive
deliberate changes (mutation 1.0). The first run of this family shipped a locked test that could not pass; this run did not.

## What did not

- Verdict "delivered with cuts" and a handoff of 0.875. All three defects raised were left open.
- One locked test (every change survives a restart) was set aside as disputed.
- Four escalations stayed open: a [major] rate limit the brief never names was added to the specification's own text, and the
  specification contradicted itself about the unit tests and the request body.
- The brief's open points (unique workshop names, signing up again after a cancel and the waiting-list place) were settled
  by assumption.

## Added value

A small, fully detected service built in 86 minutes. The invented rate limit is the same kind of specification addition
as the invented title lengths seen in the bookmarks and Java runs; the harness's check files each as a finding and
the finding stays open when the escalation does not resolve it.
