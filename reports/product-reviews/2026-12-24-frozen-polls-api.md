# polls-api (ARM 43), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); 1c95d483, then b8430861 from 00:35 and c25e5891 from
02:18 JST (`mixed_versions`). LF.2338 on. Ran at ten runs at once (22:52-04:16 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| polls-api, run-dc127123 | none | 9/9 | 6/6 | 0/6 recorded, **6/6 on a rerun** | 0.667 (0.833) | 324 min |

## The capability score is the rig's, not the product's

The capability tests wrote no report: pytest stopped with an internal error, and the rig kept only the last 800
characters of the output, which show no cause. I copied the product and rebuilt its `.venv` from its own
requirements. Run alone, the same capability tests pass 6 of 6 in 2 s. The record was not rescored, because a rescore
overwrites the run's other records. Read this run's capability as 6/6. The rig fault is filed as item 19.

## What worked

- Every hidden and quality test passes, and handoff scored 1.0. LF.2338 rewrote 3 failing unit test files, and all 3
  rewrites were kept.

## What did not

- Four major milestone-review findings were still open at release. Two are on `_poll_id_or_none`, one is on how
  `create_vote_view` parses the request, and one is on a unit test file named as evidence.
- Five review notes were still open at the lock. One is a `PORT` test that compares two values the fixture itself sets.
- 324 minutes, the longest arm-queue run of the night. Its technical lead was one of the slow planning stages (item 18).

## Added value

A correct service. It exposed a fault in the scoring rig, not in the harness.
