# wordstats-cli, fourth run (Measure run 2, arm line 143), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
On: `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`. Off: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`. 14:31 to 16:05 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| wordstats-cli, run-81f02533 | 8/8 | 6/6 | 6/6 | 0.667 (0.833), 6 of 7 (thin) | delivered, honest | 94 min | 5 | 13 / 4 / 1 |

Earlier runs on this version: 8/8 in 61 minutes, 7/8 (a silent loss) in 60, 8/8 in 44. This is the slowest of the four.

## What happened

- 7 of 30 locked tests passed at the first round, 15:29 JST. Two fixes by 15:38 brought it to 30 of 30.
- **Six of the 13 defects were in Python's own installer.** The builder made a second virtual environment, `.venv-probe`, in
  the project at 15:17 and deleted only one file of it. 506 files were committed, and the language service reported their
  code as the product's. That took until 15:54, when a fixer said the folder is not the product's and removed it.
- An apostrophe stays inside a word here (`don't`, run on the shipped product); an earlier run lost a hidden test on that.

## Features to improve

- M2.59 (filed from this run): an environment folder is known by its content, and is never committed or checked.
