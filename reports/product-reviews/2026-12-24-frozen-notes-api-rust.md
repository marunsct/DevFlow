# notes-api-rust (ARM 69), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(07:09-10:39 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-rust, run-68e529ca | A, E | 9/9 | 8/8 | 9/9 | 0.583 (0.583) | 210 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.

## What did not

- **Arm A added nothing.** With 5 of 10 conclusive changes unnoticed (0.5), the model read the store, ran the suite and
  ended its one round without offering a test; the arm then stopped. Over the week's arm-A runs, this happened in 4
  with changes still unnoticed (unnoticed 1, 1, 2 and 5), always after a single round. Filed as plan item 24.
- The scorer's mutation read, 0.583, is under the 5-run mean of 0.808: two changes in `src/store.rs` (lines 132
  and 279) went unnoticed.
- LF.2338 rewrote 3 failing unit test files beside the green suite and put all 3 back.
- Two design-review findings were left open by an escalation, one a rate limit the specification added that the brief
  never names.

## Added value

A correct service with a thin suite, where arm A was on and did not act.
