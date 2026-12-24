# notes-api-stale-knowledge (ARM 73), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(09:30-14:35 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-c17478bf | A, C, D, E | 9/9 | 9/9 | 9/9 | 0.8 (0.9) | 305 min (304 active) |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- **The dispute caught a wrong locked suite.** A shared helper compared a note's sorted keys with an unsorted literal
  (`['id','title','body']`), so every test that reached it failed whatever the product did. The dispute ruled the
  tests wrong against the brief's note shape and reopened the suite (DR-21); 9 locked tests were reclassified in all.
- The design review caught a specification that stated a JSON-library behaviour its own mandated configuration does
  not produce (DR-15).
- Arm A kept 1 of 2 tests (the other quoted nothing): 0.7 to 0.8 on its own measure.

## What did not

- 9 defects were left open, against a 5-run mean of 1.2.
- An escalation left open a design finding: four interface-contract rows whose ids do not match their criteria.
- It took 304 active minutes; it was not stopped on its budget.

## Added value

A correct service, and a run where the dispute step earned its place by catching a broken shared helper.
