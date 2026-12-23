# notes-api-change, notes-api-java, recipescale-cli, 2026-12-23 (shakedown, sealed)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on, on 57de4b64
(notes-api-java and recipescale-cli started before the 07:28 deploy, so mixed versions).

| Run | Hidden | Quality | Capability | Mutation | Wall | Arm A (its own changes) |
|---|---|---|---|---|---|---|
| notes-api-change, run-f2a7c6db | 14/14 | 8/8 | - | 0.917 | 80 min | 1.0 -> 1.0, nothing to add |
| notes-api-java, run-e22ead5d | 9/9 | 8/8 | 9/9 | 0.917 | 108 min | 0.9 -> 0.9, nothing offered |
| recipescale-cli, run-211e30e8 | 9/9 | 4/4 | 5/5 | 1.0 | 107 min | 0.6 -> 1.0, 4 of 4 kept |

## What worked

- **notes-api-change closed the shakedown.** It is the second change-request run. Its commands ran in the language's
  image (LF.2367), and it was released sealed with every hidden test passing. The frozen week started on it.
- recipescale-cli: arm A found the suite missing 4 of 10 changes and added 4 quoted tests, all kept; the scorer then
  measured 1.0. It refused one offered test that changed the product, as designed.
- Arm A did nothing where there was nothing to do: a suite already at 0.9 or 1.0 got no offers and no new tests.

## What did not

- Two runs each had locked tests reclassified under dispute (2 in notes-api-change, 1 in notes-api-java). Both were
  repaired and the runs went on; the cost was about 5 minutes each.
- notes-api-change's handoff is 0.875: its own `start.sh` set no default `DATA_DIR`, and release supplied the packs'
  default. The product works; the gap is in the handoff file.
- recipescale-cli's suite was locked with one review note open: no test of the formatting criterion uses a value
  that has to be rounded. Arm A's tests closed that gap afterwards (score 1.0). That supports filed item 1 in the plan
  (an open review finding should block the lock).
- LF.2338 was not reached in any of the three: no unit test file failed beside a green suite.

## Added value

Three more full-mark products built sealed. The shakedown ends at 17 sealed runs: 15 delivered with full hidden
marks and 2 refused (one of them passed every hidden test anyway), both causes fixed and then passed by a run of the
same kind.
