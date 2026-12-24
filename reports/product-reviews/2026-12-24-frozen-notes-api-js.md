# notes-api-js (ARM 70), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(07:14-10:13 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-js, run-1f8a1fd1 | A, C, D, E | 9/9 | 8/8 | 9/9 | 0.917 (1.0) | 179 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- Arm A offered 6 tests before the last lock and kept all 6; on its own measure the suite went from 0.4 to 1.0 of 10
  conclusive changes, the eleventh such lift tonight.
- LF.2338 fired: 3 failing unit test files were rewritten on their own beside a green suite, and all 3 were kept.
  With the unit tests the scorer's read reaches 1.0.

## What did not

- Three design-review findings, each a place where the specification says opposite things (the stored file's
  startup contract, the title's type), were left open by an escalation.
- One unit test (AC-9's read of a note) failed in 2 measurements while the locked suite passed, and was set aside.
- Tool failures (4.7%) and repeated reads were above their 5-run means, and one fix was reverted.

## Added value

A correct service with a strong suite; arm A and LF.2338 both added to it.
