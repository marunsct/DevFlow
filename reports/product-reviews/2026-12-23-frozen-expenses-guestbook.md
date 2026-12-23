# expenses-api (ARM 2), guestbook-app (ARM 3), 2026-12-23: the frozen week's first two

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on in both. Each run's
arms are its queue line's.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| expenses-api, run-5514a6e3 | C, D | 10/10 | 6/6 | 7/7 | 0.167 (0.667) | 123 min |
| guestbook-app, run-f6129170 | A, E | 9/9 | 4/4 | 7/7 | 0.667 (0.75) | 123 min |

## What worked

- Both products pass every hidden, quality and capability test, both started 08:51-08:52 JST and finished 10:54 JST.
- **guestbook-app, arm A on:** its own score rose from 0.4 to 0.9 (5 of 8 offers kept, 3 noticed no change). The scorer
  measured 0.667, against 0.333, 0.25, 0.167 and 0.667 in the family's last four runs.
- LF.2338 kept all 3 of its repairs in guestbook-app. Arm D (unit tests run when written) sent back 2 test files in
  expenses-api and both were fixed at writing.

## What did not

- **expenses-api, arm A off: mutation 0.167**, the lowest of the family's last five (0.667, 0.25, 0.333, 0.417) and
  flagged as a regression against their mean of 0.367. The suite was locked with a review note open naming the gap:
  its not-found tests use one integer id, while the interface contract also pins non-integer ids and a body with no
  expense. Filed item 1 (an open finding should block the lock) again; with arm A off, nothing strengthened it later.
- guestbook-app's suite was also locked with a review note open (nothing proves the list refreshes after a signing).

## Added value

The week's first two runs point the same way as the shakedown: with arm A on, the scorer's mutation is at the top of
its family's range; with it off, at the bottom of its own. They are two different families, not a pair; the analysis
compares within family as each family's complementary runs come in.
