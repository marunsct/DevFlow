# tasks-api, third run (Measure run 2, arm line 113), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. 01:53 to 04:27 JST, not
paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| tasks-api, run-3b89a166 | 10/10 | 7/7 | 8/8 | 0.5 (0.833), 12 of 14 | delivered with known defects, honest | 154 min | 6 | 3 / 2 / 0 |

Earlier runs on this version: 10/10 in 106 and 96 minutes.

## What happened

- Two sprints. Every locked test passed at the first measurement of each: 9 of 9 at 03:20 JST and 20 of 20 at 03:46.
- One real fault was found and fixed: `DELETE /items/{id}` with an id too large for the database answered 500.
- The milestone review noted that no test held that fix, and accepted the sprint. The release check then held the release
  for the same finding. The hold took 26 minutes, 17 of them on plans rejected because no work order listed
  `test_api.py`, the locked suite's file (M2.34). Plans were rejected for that reason in both sprints too.
- The hold built the missing tests: `tests/test_main.py` now asks for ids just past the database's limit. The finding was
  still listed as open at release, and is why the verdict says "with known defects".

## Features to improve

- M2.34: the harness gave `test_api.py` to testing by itself at 04:03 JST, and the plan check rejected the plan for the same file
  at 04:07.
- M2.36 (second case): a finding that asks for a test closes when the hold has built that test and it passes.
- A finding that only asks for a unit test should go back to testing as one work order, not hold a release for a new plan.
