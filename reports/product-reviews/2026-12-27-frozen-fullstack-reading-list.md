# fullstack-reading-list (ARM 188), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 14:48 JST,
completed 18:07 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-587eb147 | C, E | 10/10 | 5/5 | 8/8 | 0.417 over 12 (0.667) | 1.0 | delivered_with_cuts | 197.9 min |

## What worked

- Full marks on every hidden set, handoff 1.0, no silent loss, false acceptance or false alarm.
- LF.2338 fired: 3 failing unit test files rewritten beside a green suite, all 3 kept.

## What did not

- The cut: 1 unit test was set aside when the CI file's unit test step failed at release while the locked acceptance
  suite passed.
- 3 locked tests (AC-4/5/6 remove and status controls) were reclassified under dispute; none cost a hidden test.
- The suite was locked with eight review points open (server-side refusal of a bad add, one member of the whitespace
  kind, views not re-checked after a change, AC-7 "near the top" read as above the form). Its mutation read is 0.417
  (0.667 with unit tests); arm A was off. 10 interface-contract lines were not checked at release.

## Filed

Nothing new.
