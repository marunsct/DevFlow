# accesslog-cli (ARM 84), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(22:28 12-24 to 00:24 12-25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| accesslog-cli, run-9f7d065e | A, C, E | 9/9 | 4/4 | 6/7 | 1.0 (1.0) | 1.0 | 115 min |

The week's other two: ARM 7 (no arms) 9/9, 7/7, mutation 0.6, 89 min; ARM 57 (all four arms) 9/9, 6/7, 0.75, 125 min.

## What worked

- Delivered clean: full hidden marks, handoff 1.0, locked suite 16/16, verdict honest.
- Mutation 1.0 (8 conclusive changes, all caught by the locked suite alone), the week's highest accesslog score.
  Arm A measured the same 1.0 and had nothing to add.
- 115 minutes (ARM 7: 89 minutes wall, with a server outage in it; ARM 57: 125).

## What did not

- One capability test lost, as in ARM 57: a line whose size is not a number is skipped, yet its bytes are still
  added to the total (310 against 10).

## Added value

A small CLI delivered quickly with a suite that caught every change the scorer tried.
