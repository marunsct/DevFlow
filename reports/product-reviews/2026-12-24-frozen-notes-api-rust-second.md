# notes-api-rust (ARM 87), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(19:19-22:48 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-rust, run-bcfa1d9f | C | 9/9 | 8/8 | 9/9 | 0.7 (0.7) | 209 min |

## What worked

- Full marks on every hidden set; locked suite 12/12 at release; verdict honest (delivered with cuts).
- 194 active minutes, inside the 240-minute green budget.
- Mutation 0.7 (7 of 10 conclusive changes caught), above the week's first rust run's 0.583 (ARM 69, arms A and E).

## What did not

- One change went unnoticed at release (`src/store.rs` line 105, `+ 1` made `- 1`).
- The scorer's mutation step took over 15 minutes on a Rust product with ten runs sharing the machine, so
  `loop.sh score` timed out at 900 s before its quality and KPI steps; they were run on their own afterwards. Rust
  products need the longer score time-out the CAP runs use.
- LF.2338 rewrote 2 failing unit test files beside the green suite and put both back; one unit test was set aside.
- Handoff 0.875: the README does not say how to run the tests.
- Six design-review findings were left open by an escalation, again including a rate limit the brief never names.

## Added value

A correct Rust service with a middling suite; arm C was the only arm on.
