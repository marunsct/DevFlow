# notes-api-stale-knowledge (ARM 269), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 16:53 JST,
completed 20:49 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-stale-knowledge, run-deec03c3 | C, D, E | 9/9 | 9/9 | 9/9 | 0.833 over 12 (1.0) | 1.0 | delivered | 235.3 min |

## What worked

- Full marks on every hidden set, verdict `delivered`, handoff 1.0, no silent loss, false acceptance or false alarm.
- Arm D (LF.2349) fired: 3 test files checked at writing, 2 sent back and fixed at writing.
- Mutation 0.833 for the locked suite, 1.0 with the unit tests, with arm A off.

## What did not

- 1 locked test (AC-3/AC-10, `GET /notes/{id}` 200 or 404) was reclassified under dispute. It cost no hidden test.
- An escalation left a design-review contradiction open (the PRAGMA mechanism stated two ways); 10 interface-contract
  lines were not checked at release.

## Filed

Nothing new: a dispute that cost nothing, as with csvsum and numerals (item 45 tracks the ones that cost).
