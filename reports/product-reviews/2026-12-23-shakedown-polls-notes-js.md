# Shakedown, 2026-12-23: polls-api and notes-api-js (sealed)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on. Mixed versions
(the 03:41 and 04:48 deploys).

| Run | Wall (JST) | Hidden | Quality | Capability | Mutation | Verdict |
|---|---|---|---|---|---|---|
| polls-api, run-df50b61e | 02:35-04:35 | 9/9 | 6/6 | 6/6 | 0.67 | delivered with cuts |
| notes-api-js, run-ea125a74 | 02:35-04:51 | 9/9 | 8/8 | 9/9 | 0.92 (1.0 with unit tests) | delivered |

## What worked

- Full hidden, quality and capability marks on both. Both verdicts honest.
- **Arm A's largest effect so far, on notes-api-js.** Before the last lock the locked suite missed 5 of 10 conclusive
  changes. In 3 rounds the writer offered 9 quoted tests; 7 were kept and 2 refused as noticing no change. The step's
  score rose from 0.5 to 0.8 in 115 seconds. The scorer's own mutation check then measured 0.92, the strongest
  service-family suite of the night.
- **LF.2365 confirmed live.** notes-api-js finished its strengthening a minute after the 04:48 deploy. Its transcript
  holds the record, and its switch record lists `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK` as fired.

## What did not

- **polls-api: the suite was locked with two findings open.** One test names a criterion the product does not have.
  The brief's own rule that "Anna" and "anna" are one voter is held by no locked test. Arm A was reached on polls-api,
  but the run escalated and reached release without the step firing. Mutation was 0.67, with 6 defects left open (mean
  2).
- notes-api-js: one locked test on the whole interface was reclassified under dispute.

## Added value

Two correct services. notes-api-js is the clearest case yet for arm A: the suite it strengthened is the one the scorer
rates highest. As with textkit-lib, a run that escalates reaches release without the strengthening firing; the
frozen week will show how often that happens.
