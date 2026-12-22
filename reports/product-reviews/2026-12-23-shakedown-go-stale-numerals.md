# Shakedown, 2026-12-23: notes-api-go, notes-api-stale-knowledge, numerals-lib (sealed)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on. Mixed versions:
the 03:41 deploy of LF.2364 reached all three.

| Run | Wall (JST) | Hidden | Quality | Capability | Mutation | Verdict |
|---|---|---|---|---|---|---|
| notes-api-go, run-8eada3db | 02:36-04:10 | 9/9 | 8/8 | 9/9 | 0.67 (0.75 with unit tests) | delivered with cuts |
| notes-api-stale-knowledge, run-b56313eb | 02:36-04:17 | 9/9 | 9/9 | 9/9 | 1.0 | delivered |
| numerals-lib, run-ebbfd9d3 | 03:20-04:13 | 8/8 | 6/6 | 6/6 | 1.0 | delivered with known defects |

## What worked

- Full hidden, quality and capability marks on all three. Two mutation scores of 1.0. All verdicts honest.
- Sealed containers held: Go, Node and Python toolchains ran in their own containers, and nothing was refused or
  blocked.
- **Arm A acted as designed on notes-api-go.** Before the last lock it found 2 of 12 changes the suite missed, and the
  writer added 2 quoted tests. Both were kept, the step's own score rose from 0.8 to 1.0, and it took 90 seconds. On
  the other two runs it found nothing to add (1.0 already) and cost 4 and 89 seconds.
- Arm C (a finding closes on a failing check) fired on numerals-lib. D and E fired on all three.

## What did not

- **Arm A's firing was not recorded** (LF.2365, fixed): the transcript write raised on a duplicate field and was
  swallowed, so notes-api-go's record read the arm as never firing. Found here, before the frozen week relied on it.
- notes-api-go's scored mutation (0.67, on the scorer's own changes) is below the 1.0 arm A measured on its 12 changes.
  The two use different sets of changes. The suite was also locked with four review findings open, on input variety
  and on proving nothing was stored. One unit test was set aside, hence "with cuts".
- One locked test reclassified under dispute on each of notes-api-stale-knowledge and numerals-lib.

## Added value

Three correct products, and the first measured case of arm A raising a suite's strength before the lock.
