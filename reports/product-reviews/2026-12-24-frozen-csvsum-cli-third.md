# csvsum-cli (ARM 86), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(11:34-13:47 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| csvsum-cli, run-80886bd8 | A, D, E | 9/9 | 6/6 | 6/6 | 1.0 (1.0) | 133 min |

## What worked

- Full marks on every hidden set, and the locked suite caught every conclusive change (12 of 13 tried).
- 133 minutes. The family's previous frozen run (arms C and D, mixed versions) was stopped on its budget at 393
  active minutes with the same hidden marks.
- Arm D checked 2 unit test files at writing: 3 sends back, all 3 fixed there. Arm A found the suite already at
  full strength and added nothing.

## What did not

- Two design-review findings rated major were left open by an escalation: an exact error text that contradicts the
  program name the specification itself pins, and an output length the brief never sets.
- Four notes on the locked suite were open at the lock, among them no test that semicolon-separated files are
  worked out, which the brief asks for (the hidden tests passed it).
- Handoff 0.833.

## Added value

A correct tool with a full-strength suite, in a third of the previous run's time.
