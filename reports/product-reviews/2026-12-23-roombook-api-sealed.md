# roombook-api, 2026-12-23 (shakedown, sealed)

run-740461d9, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on.
Started 05:49 JST, finished 07:56 JST, wall 127 minutes. Mixed versions (the 06:03 and 07:28 deploys).

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 10/10 | 5/5 | 6/6 | 0.917 (0.923 with breaks) | all present | none |

## What worked

- **Arm A's gain carried over to the scorer here.** The locked suite missed 6 of 10 of arm A's own changes (0.4). The
  writer offered 13 quoted tests, 8 were kept, and the step's score rose to 1.0. The scorer, trying its own changes,
  measured 0.917, against 0.667 and 0.583 for the two earlier roombook-api runs without arm A, on the same model and
  the same hidden 10/10.
- Locked suite 52 passed, 0 failed; visible and hidden agree (gap 0). Every brief edge held.
- No broker refusals and no egress blocks during the run.

## What did not

- 4 of arm A's 13 offered tests were refused as "could not be cut from its file": the writer quoted a test that could
  not be taken out of the file on its own. That is a third of the offers lost to a mechanical cause; filed to look at
  after the frozen week, not a fault in the product.
- One interface-contract line (the start command, `sh start.sh`) was not checked at release, because the checking role
  may not run `sh`. It is already a known gap kind (7% of runs before a lost hidden test). It cost nothing here.
- The suite was locked with one review note open: the error-contract file tests things (405, an unknown path, a
  non-JSON body) that no criterion asks for. Those tests pass, so it is noise, not a loss.
- Redundant reads 0.062 against a five-run mean of 0.036: the strengthening stage re-reads the suite each round.

## Added value

A full-marks product built sealed. Its suite is the strongest of the three roombook-api runs by the scorer's measure.
That is one pair, not a result; the frozen week's paired runs (arm A on and off within a family) will show whether it
holds.
