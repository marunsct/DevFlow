# notes-api-go (ARM 10), 2026-12-23

run-9e573a0f, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version). Queue line 10:
arms A and E on, C and D off; LF.2338 on. Started 11:54 JST, finished 13:36 JST, wall 103 minutes, all of it under ten
runs at once.

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | 0.833 | all present | none |

## What worked

- A Go service built sealed passes every hidden, quality and capability test in 103 minutes at ten runs.
- The locked suite caught 0.833 of the scorer's changes. Arm A measured it at 0.8 on its own changes and offered
  nothing; here its measure and the scorer's agree.

## What did not

- The suite was locked with a review note open, this time the other way round: the refusal tests demand a non-empty
  `error` string the brief does not fix (it says only "refused with 400 or 422, and nothing is stored"). A correct
  product with another body would fail them; this one happened to match.
- Tool failures 3.8% against a mean of 2.2%.

## Added value

A correct product built entirely under the heavier load, in about the time six-run runs of this family took.
