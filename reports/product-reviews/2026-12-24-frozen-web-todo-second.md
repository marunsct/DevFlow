# web-todo (ARM 51), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), b8430861, then c25e5891 from 02:18 JST (LF.2370;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (01:15-03:48 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| web-todo, run-d4ee191e | A, C, D, E | 10/10 | 6/6 | 6/6 | 0.583 (0.667) | 153 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0.
- Arm A fired. It offered 4 tests and kept 2; the other 2 were refused because they quoted nothing from the brief.
  At the lock, the suite went from catching 0.6 of 10 changes to 0.8.

## What did not

- The final mutation score, 0.583, is below the 0.8 measured at the lock. The two are measured on different samples
  of changes, so they do not compare exactly, but arm A's gain looks smaller by release.
- Escalation DR-12 left three items open: a contradiction about external dependencies, a major code-review finding
  in `main.js`, and a sprint whose criteria were never all met. AC-16 was deferred, though its locked tests pass.
- The locked suite finds an error message by its element id (`#form-error`), which no person sees.
- Two unit tests failed in the CI step at release and were set aside. LF.2338 rewrote one file, and the rewrite was
  put back.

## Added value

A correct app, the second web-todo run of the frozen week. Arm A helped, but less than the lock-time number shows.
