# fullstack-reading-list and tasks-api (Measure run 2, queue lines 51 and 49), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. tasks-api: both arms
off, 01:22-03:1x JST. fullstack-reading-list: the two-rounds stop on, LF.2338 off, 01:55-03:1x JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-218bc84a | 10/10 | 5/5 | 8/8 | 0.417 (0.75), 12 of 19 | delivered, honest | 85 min | 5 | 9 / 2 / 4 |
| tasks-api, run-d7fead81 | 10/10 | 7/7 after the rig fix (6/7 as first scored) | 8/8 | 0.583 (0.917), 12 of 12 | delivered, honest after the rig fix | 96 min | 5 | 3 / 2 / 1 |

## What happened

- fullstack-reading-list: full marks. Round 0 raised the status filter (AC-4) and the finished count (AC-5) on the page;
  both were fixed. 9 defects were raised, the most of any small run this night, and 4 are counted open, yet nothing
  cost a hidden test. The mutation score of 0.417 (5-run mean 0.633) adds to the recurring note on page products.
- tasks-api: first scored as a silent loss on the quality check "a password is never stored as given", which
  failed with FileNotFoundError on `tasks.db-wal`. The product did nothing wrong. The check lists the data folder, and
  SQLite removed its write-ahead log before the check read it. **Rig fix LF.2463** in the four rigs with that check
  (tasks-api, tasks-api-change, medium-1, medium-2), with a test that fails on the old rigs. Scored again beside its
  record (`data/bench/rig-fixed/`): 7/7 quality, verdict honest. No harness change, so Measure run 2 stays on its SHA.
- tasks-api's `identical_call_rate` is 0.196, against a 5-run mean of 0.027 and the highest seen in this Measure run
  (signups-api 0.101, polls-api 0.102, wordstats-cli 0.101 earlier). `tool_failure_rate` 0.039 (mean 0.007).

## Features to improve

- The identical-call rate keeps rising on service products. Total it with the recurring notes at the end of Measure
  run 2, and open a few of tasks-api's repeated calls to see which tool is called again with the same arguments.
