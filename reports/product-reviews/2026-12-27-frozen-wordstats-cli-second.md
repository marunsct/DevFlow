# wordstats-cli second run (ARM 115), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 12:02 JST,
completed 14:37 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| wordstats-cli, run-7765065e | A, C, E | 8/8 | 6/6 | 6/6 | 1.0 over 6 (1.0) | 0.833 | delivered | 154.3 min |

## What worked

- Full marks on every hidden set, verdict `delivered`, no silent loss, false acceptance or false alarm.
- The locked suite killed every one of the 6 conclusive mutants.
- Arm A was reached but offered nothing: the suite already read 1.0 before its last lock.

## What did not

- Handoff 0.833: the scorer found the README does not say how to start the product.
- 2 locked tests were reclassified under dispute (AC-2 top words; AC-7/AC-11 count definitions). Neither cost a hidden
  test.
- One interface-contract line (AC-6) was not checked at release, and an escalation left a design-review contradiction
  ("temp file") open.

## Filed

Nothing new.
