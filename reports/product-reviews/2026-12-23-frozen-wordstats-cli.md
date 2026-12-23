# wordstats-cli (ARM 5), 2026-12-23

run-72838af3, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version). Queue line 5:
all four arms off; LF.2338 on. Started 10:23 JST, finished 12:25 JST, wall 122 minutes. It failed at 11:48 on Postgres
refusing connections and was resumed at 11:52 at the same stage; it then ran under ten runs at once.

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 8/8 | 6/6 | 6/6 | 0.5 (1.0 with unit tests) | all present | none |

## What worked

- Every hidden, quality and capability test passes. The unit tests catch every change the scorer tried (1.0).
- It went on after the database failure with nothing lost.

## What did not

- **The locked suite alone caught half the scorer's changes (0.5)**, against a mean of 0.81 for the family's two earlier
  scored runs with mutation. This is the all-arms-off line, so no strengthening ran.
- Two locked tests on the ordering of the top words (by count, then alphabetically) were reclassified under dispute.
- One model reply was lost to the length limit (6% of the run's output) and identical calls were 3.5% against a mean of
  0.6%. Both fall in the stretch after the ten-run change, when calls were taking 100 to 300 seconds; one run cannot
  say whether the load caused them.

## Added value

A correct product, and the week's first all-off line: the locked suite on its own sat well below its family's earlier
runs, while the unit tests made up the difference.
