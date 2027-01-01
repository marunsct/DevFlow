# notes-api-csharp, second run (Measure run 2, arm line 106), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arm:
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. 23:38 JST on 01-01 to
00:41 on 01-02, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-csharp, run-e985d891 | 9/9 | 8/8 | 9/9 | 0.75 (0.833), 12 of 12 | delivered, honest | 63 min | 3 | 1 / 1 / 0 |

The first run had the same marks in 106 minutes and 8 rounds, with the same arms.

## What happened

- The first build did not compile: `Program.cs` called `ReadAsStringAsync` on the request, which has no such method. The
  language service named the line, and one fix closed it. All 14 locked tests then passed.
- The milestone review sent the work back once for a unit test that did not check the file on disk after a refused
  request. That took 20 minutes, and the release followed without a hold.
- The design review raised "the specification adds soft delete", quoting `soft delete, undo, version history;`.
  That is a false alarm: the words stand in the specification's list headed "Defers (not built, not stubbed)". A ruling
  was spent on it.

## Features to improve

- M2.35 (new): a behaviour named in a list of what is not built is not an addition.
- The run shows what this brief costs when no hold, dispute or rejected plan (M2.34) gets in the way: about
  an hour.
