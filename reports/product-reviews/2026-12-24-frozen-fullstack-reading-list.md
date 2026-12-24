# fullstack-reading-list (ARM 72), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(08:57-14:08 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| fullstack-reading-list, run-7a0752b2 | A, C, D, E | 10/10 | 5/5 | 8/8 | 0.333 (0.5) | 311 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- It finished at 310 active minutes. At 12:53 I expected the 240-minute green limit to stop it; it handed on to
  new work and finished, so the check did not stop it (I did not find why).
- Arm D checked 2 unit test files at writing: 3 sends back, 2 fixed there.

## What did not

- The suite is weak: it caught 0.333 of 12 conclusive changes (0.5 with the unit tests). Arm A was on but never
  reached its step. The acceptance review sent the same gap back in rounds 3 and 4 (no test changes a book's status
  while a filtered view shows), and the suite locked with it open.
- AC-6 ships deferred: it could not be made to pass after fixes and a re-plan. The hidden tests still pass.
- After an escalation (DR-21), two code-review findings rated major had one fix pass each and were not reviewed
  again; a design finding (the corrupt-file warning in two wordings) stayed open.
- A 30-line `validation.js` under the served code is imported by nothing.

## Added value

A correct small full-stack product; its own suite would not have caught much.
