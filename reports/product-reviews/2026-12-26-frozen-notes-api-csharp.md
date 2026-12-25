# notes-api-csharp (ARM 93), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran with four to five
runs at once (23:53 12-25 to 01:34 12-26 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| notes-api-csharp, run-b1524ea7 | C | 9/9 | 8/8 | 9/9 | 0.417 over 12 (0.5) | 1.0 | delivered | 101 min |

## What worked

- Full marks on every hidden set. The locked suite ended 10 passed, 0 failed, and handoff was 1.0.
- A test round traced 16 failures to one cause, `POST /notes` hanging on a deadlock, and the fix that removed it
  unblocked them.

## What did not

- The locked suite is weak: mutation 0.417 over 12 conclusive changes, against a 5-run mean of 0.653, and 0.5 with the
  unit tests. Arm A (strengthener) was off on this run, so nothing added tests before the lock.
- 7 defects were left open at release, against a 5-run mean of 1.2. None cost a hidden test.
- LF.2338 fired once: it rewrote a failing unit test file, and the rewrite was put back (0 kept).
