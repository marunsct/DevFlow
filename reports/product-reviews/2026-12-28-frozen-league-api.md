# league-api (ARM 222), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 08:34 to 13:16
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| league-api, run-1ccec075 | A, D | 9/9 | 6/6 | 8/8 | 0.583 (0.583) | 1.0 | delivered with cuts | 282 min |

## What happened

- The product is right by every hidden set. It shipped "with cuts", not failed.
- At 11:44 JST the third test round ran out of remediation attempts. Every acceptance test that was due passed,
  and only the unit tests failed, so the run escalated. A code review after the escalation then took one fix pass on
  `store.js`. Four rounds of locked-suite strengthening followed, and then release.
- One of the project's unit tests still ships failing. The project's unit tests did not finish because their run hit its time
  limit, so the release names it.
- Arm A (LF.2347) kept 4 of the 7 tests it offered. It refused 3 because they noticed no change. The locked suite's
  mutation score rose from 0.4 to 0.8 over the 10 conclusive changes it tried. The scorer's own mutation pass reads
  0.583. The release check named two changes the locked suite did not notice: `server.js` line 51 (`||` to `&&`) and `standings.js` line 44 (`!==` to `===`).
- Arm D (LF.2349) checked 4 test files as they were written. All 4 loaded, and none was sent back.
- The run's tool failure rate was 3.3% (7 of 210 calls), against a 5-run mean of 1.4%. The scorer flags this as a
  regression.
- The release record lists nine review notes that were open when the suite was locked. These include a case-only
  name clash that the suite never posts on its own, and a missing `DATA_DIR` folder that the suite never tests. The
  hidden sets pass on both.

## Filed

Nothing new.
