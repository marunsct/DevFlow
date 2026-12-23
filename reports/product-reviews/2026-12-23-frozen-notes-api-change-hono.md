# notes-api-change (ARM 8), notes-api-hono (ARM 12), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on in both. Both ran
wholly at ten runs at once.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-change, run-281e0afb | A, C, D, E | 14/14 | 8/8 | - | 0.833 | 188 min |
| notes-api-hono, run-ab9eba5f | none | 9/9 | 8/8 | 9/9 | 0.5 (0.75) | 148 min |

## What worked

- Both products pass every hidden and quality test; the change run passes all 14 hidden tests of the changed brief.
- notes-api-change: arm A offered 4 tests before the last lock, kept 4 (one refused for changing the product), and
  raised the locked suite's score from 0.9 to 1.0 over 10 conclusive changes. Its mutation score is 0.833.
- notes-api-hono: few wasted calls (tool failures 1.9%, redundant reads 3.4%, no identical calls). LF.2338 rewrote 2
  failing unit test files beside a green suite and put both back.

## What did not

- **notes-api-change's testing specialist kept writing a test file the harness refuses.** Its `test_server.py` read
  `server.py` as text and imported nothing, so `write_artifact` refused it, 13 times in one 21-minute stage
  (31 model calls), the repeat note included. Tool failures were 10% of calls, identical calls 7.3%, redundant reads
  16%: the worst of the week so far. Filed as item 11.
- notes-api-change: 10 interface-contract lines were not checked at release and one locked test was reclassified under
  dispute (tag and search together).
- **notes-api-hono's suite was locked without a restart test.** Six review notes were open at the lock, four about the
  brief's persistence rule ("Notes survive a restart"): no test stops the service and starts it again, and none looks
  under `DATA_DIR`. With arm A off nothing strengthened it: 0.5 alone, and three code changes went unnoticed. A
  blocking review finding (stored data destroyed) was still open at release, and 3 defects were left open. The hidden
  tests passed anyway. This is item 1 again.

## Added value

Two correct products. The change run shows arm A doing its job (0.9 to 1.0 on the locked suite); hono shows the cost
of the lock taking open review notes: the product's main persistence promise went untested by its own suite.
