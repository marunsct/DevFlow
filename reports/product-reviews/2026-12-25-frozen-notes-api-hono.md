# notes-api-hono (ARM 264), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(22:25 12-24 to 00:49 12-25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| notes-api-hono, run-abb0cf02 | A | 9/9 | 8/8 | 9/9 | 0.833 (1.0) | 1.0 | 144 min |

The week's other run: ARM 59 (all four arms), run-49b26187, 9/9, 8/8, 9/9, 0.833 (0.917), 91 min.

## What worked

- Full marks on every hidden set, handoff 1.0, locked suite 15/15, verdict honest (delivered with known defects).
- **Arm A did its work:** 7 tests offered, 5 kept (2 refused as noticing no change), and its own read rose from 0.6 to
  0.9 over 10 conclusive changes. The scorer read 0.833 on the locked suite and 1.0 with the unit tests.
- LF.2338 rewrote one failing unit test file beside the green suite and kept it.

## What did not

- Five design-review findings were left open by an escalation, all on the specification saying opposite things
  (`DATA_DIR`, which code reads settings, how unit tests run).
- The suite was locked with gaps the reviewer named (no test of PUT or DELETE on an unknown id, nor of a non-integer
  id), though the hidden tests found no fault there.

## Added value

A correct service where arm A found a thin suite (0.6) and strengthened it to 0.9 before the lock.
