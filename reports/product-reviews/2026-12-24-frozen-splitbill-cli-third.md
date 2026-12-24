# splitbill-cli (ARM 214), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(20:56-23:39 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| splitbill-cli, run-442c52e8 | A, C | 10/10 | 4/4 | 6/7 | 0.583 (0.667) | 162 min |

The week's other two: ARM 29 (A, E) 10/10, 7/7, 0.833, 220 min; ARM 67 (C, D) 9/10 with a false acceptance, 5/7,
0.833, 147 min.

## What worked

- Full hidden marks, handoff 1.0, locked suite 33/33, verdict honest.

## What did not

- **Arm A ran and offered nothing:** its own read was 0.9 (1 of 10 conclusive changes unnoticed), and the round
  ended with no test offered (plan item 24). The scorer's own changes found more gaps: 0.583, the week's lowest splitbill mutation score (`src/format.js`
  line 69, `true` made `false`, went unnoticed at release).
- One capability test lost: over many payments the balances drift from the exact shares rounded once (anna -264.10
  against an exact -264.13). The brief's own edges held 4/4.
- Two unit tests were marked skipped at release after the CI file's unit step failed them while the locked suite
  passed; LF.2338 rewrote one failing unit test file and put it back.
- An escalation left the sprint's acceptance open (DR-16) after it was planned once and still not accepted.

## Added value

A correct CLI with a thin locked suite: arm A's sample (0.9) and the scorer's (0.583) disagree on the same product,
so a high arm-A read alone is no proof of a strong suite.
