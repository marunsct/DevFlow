# notes-api-falcon (ARM 247), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 16:37 to 19:08
12-26 JST, one of four live runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-falcon, run-da1e8a7f | C, D, E | 9/9 | 8/8 | 9/9 | 0.583 over 12 (0.583) | 1.0 | not_deliverable | 151.5 min |

## What worked

- Every hidden, quality and capability test passed.
- Arm D (LF.2349) fired: 3 test files sent back at writing, 1 fixed there.

## What did not

- The release called it not deliverable, and on the stranger replay that holds: `sh start.sh` on a fresh checkout with
  only `PORT` set exits at once with "DATA_DIR: unset". The hidden rig sets the data folder itself, so its tests never
  saw this. The README's start section was a code-review finding left open after escalation.
- A harness probe sent 16 creates at once: 15 answered 201, one got no answer.
- The sprint was re-planned once and still ran out of remediation attempts (locked suite 21 passed, 1 failed).
- The suite's mutation read was 0.583 (Arm A off); it missed `or` made `and` at `notes_api/api.py` line 236.
- 151 active minutes; the acceptance suite's POST timeouts made each test run take 3 to 5 minutes for a while.
