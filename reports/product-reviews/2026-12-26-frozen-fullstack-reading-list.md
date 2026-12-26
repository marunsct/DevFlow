# fullstack-reading-list (ARM 285), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 17:42 to 20:21
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-00426fcf | A | 10/10 | 5/5 | 8/8 | 0.583 over 12 (0.583) | 1.0 | not_deliverable | 159.5 min |

## What worked

- Every hidden, quality and capability test passed.
- It came through a long fix spell (22 unit tests erroring in a before-hook, a timer mock the runtime lacked) to a
  locked suite of 16 passed, 2 failed.

## What did not

- The release called it not deliverable, on real findings: AC-1 and AC-5 shipped deferred after fixes and a re-plan;
  a blocking milestone-review finding stayed open (`renderList` never removes the on-screen empty-state row once the list
  fills); the page broke its interface contract on AC-5; two locked tests were reclassified under dispute.
- The stranger replay could not install it: `npm install` failed in the native build of `better-sqlite3` with a network
  error. That did not change the verdict here, but it would fail any product whose dependency builds from source; filed
  as plan 3.00 item 46.
- The suite's mutation read was 0.583. Arm A was on but LF.2347 was not reached.
- 160 active minutes.
