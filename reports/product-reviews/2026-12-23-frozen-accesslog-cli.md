# accesslog-cli (ARM 7), 2026-12-23

run-f9cbc003, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version). Queue line 7:
all four arms off; LF.2338 on. Started 11:08 JST, finished 12:36 JST, wall 89 minutes. It failed at 11:48 on Postgres
refusing connections and was resumed at 11:52 at the same stage; most of it ran under ten runs at once.

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 9/9 | 4/4 | 7/7 | 0.6 over 5 changes, thin (1.0 with unit tests) | all present | none |

## What worked

- Every hidden, quality and capability test passes, in 89 minutes despite the database failure and the heavier load.
- LF.2338 rewrote one failing unit test file beside a green suite and kept it. The unit tests caught every change.

## What did not

- The suite was locked with a review note open: no test checks that `--top` limits the JSON output; every JSON test
  runs with the default five. Filed item 1 again, and with the arms off nothing strengthened it.
- Only 5 of the scorer's changes were conclusive, too few to compare.
- Identical calls were 8% against a mean of 1.9%. This is the second run after the ten-run change with identical calls
  well above its mean (wordstats-cli 3.5%); worth reading across the next runs before calling it load.

## Added value

A correct product, quickly. The open review note is the same gap as in several earlier runs today: the review sees the
weak test and the lock goes ahead.
