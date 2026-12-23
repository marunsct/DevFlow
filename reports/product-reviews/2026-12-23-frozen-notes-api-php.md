# notes-api-php (ARM 4), 2026-12-23

run-c48107f4, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version). Queue line 4:
arms A and E on, C and D off; LF.2338 on. Started 10:07 JST, finished 12:02 JST, wall 115 minutes. It failed at
11:48 on Postgres refusing connections (ten worker pools filled its 100) and was resumed at 11:52 at the same stage.

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | 0.917 | all present | none |

## What worked

- Every hidden, quality and capability test passes, and the run went on after its database failure with nothing lost.
- **Mutation 0.917**, against 0.667 for the shakedown's notes-api-php this morning. Arm A found the locked suite already
  at 1.0 on its own changes and offered nothing; the strength came from the suite as written.
- 115 minutes against 196 for the shakedown's run of the same family.

## What did not

- One locked test was reclassified under dispute: the acceptance command's own exit code and reporter (a test about
  the tooling, not the product).
- An escalation left a design finding open: the specification added a rate limit and soft delete the brief never
  names. The product passed every hidden test regardless.

## Added value

Two notes-api-php runs on one day with the same arms on scored 0.667 and 0.917: the spread within one family and
setting is wide, which is why the week compares many runs per family rather than single pairs.
