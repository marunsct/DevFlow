# tasks-api-change, trial run on the order of work, 2027-01-03

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Started on 8e2ff8c3, resumed on b26e831f at 23:38 JST (mixed versions).

| Run | Hidden | Quality | Capability | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|
| tasks-api-change, run-de0ad4f7 | 15/15 | 7/7 | 7/7 | delivered, rightly | 111 min | 3 | 2 / 2 / 0 |

No mutation score was recorded. Handoff 0.875: no CI file, which an existing project without one does not get.

## What happened

- The suite was written from 14:38 to 15:19 UTC, 41 minutes, in four writings and three model reviews. That is the largest share of the run.
- At the second round two of the harness's own checks raised false findings again and were given to the QA lead as suspected:
  - Ten regression tests "pass although no sprint has built anything yet". The brief asks that existing behaviour stays as it is, so they must
    pass. Fixed (LF.2615).
  - "No test calls `GET /items?done=true`". A test did, through a helper that takes the query apart from the path. Fixed (LF.2616).
  - How many of the 41 minutes they cost is not measured: the model reviews had findings of their own in the same rounds.
- The build had two defects, each fixed in one attempt: a database lock that stopped the suite's own set-up, and a unit test. That unit test
  expected a refusal (422) where the service answered 201; the fix rewrote the test ("tests only", the locked suite being green).
  The new test no longer asks about a user name of spaces only. Hidden and quality tests pass.
- The release names the development server (`http.server`). True of the project as it was given.

## Features to improve

- LF.2615 and LF.2616. Nothing else new.
