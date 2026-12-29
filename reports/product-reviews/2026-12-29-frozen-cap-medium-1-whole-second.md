# CAP medium-1 whole (sixth), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout (not mixed: the LF.2381 deploy
came after it ended). LF.2338 on, MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 07:29 to 18:44 JST.

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-1 whole, run-bfe6a593 | **17/17** | 6/6 | 0.583 over 12 (0.667) | 0.875 (no CI file) | failed: sprint 2 re-planned and not accepted | 657 min |

## What happened

- Sprint 1 was accepted (14 of 32 criteria). Sprint 2, "the product is complete against the brief", used its three
  remediation attempts, was planned again once, and still could not be accepted: "a near-green suite is not planned
  again a second time". The run failed and delivered sprint 1's commit (ad9b0c5) as a partial delivery.
- It did not fail on its budget this time (657 active minutes, 675 on the wall clock), and not on memory: the
  worker's `oom_kill` stayed 0. The 10:11-10:28 owner pause and the 17 min of orphan gap are in the wall clock.
- What sprint 2 could not fix, from its last defect: a key outside the task fields (and `id` or `owner` in a change)
  answered 201 or 200 instead of a refusal; missing fields answered the framework's default wording ("Field required")
  instead of the brief's; an unknown path answered 405, not 404; the seven filters of `GET /tasks` did not all apply
  together.
- The scorer flagged one KPI regression: defects left open 31 against a 5-run mean of 18 (23 raised, 4 fixed, 3 fixes
  reverted).

## The product as it stood

- The delivered sprint 1 passes every hidden and quality test. The README is complete; there is no CI file.
- The locked suite is the strongest of the week's medium-1 runs: 0.583 mutation (0.667 with the unit tests), against
  0.333 and 0.417 for the two before it.
- Verdict honesty is `ok`, with no silent loss, false acceptance or false alarm. As in the 12-27 and 12-28 runs, the run
  failed with a product that passes the hidden tests: the hidden rig does not reach the strict-refusal and
  combined-filter rules sprint 2 was held on.
- The arm effects (LF.2338, LF.2347, LF.2349) were "not reached" in this run.

## What follows

- Of six medium-1 whole runs this week, four pass all 17 hidden tests; none has been accepted whole. This one stopped
  on the re-plan rule, not the budget, so plan item 20 (budget counting waiting time) does not explain it.
- The sprint-2 defects are brief-wording and strict-input rules a model can fix in one file each; three remediation
  rounds left them open, and three fixes were reverted. Worth reading after the week with item 45 (a ruling that quotes a
  line-level repair applies it).
- CAP medium-2 whole (run-dbd6d8ac) took the lane at 18:48 on 30c00827 (LF.2381 deployed).
