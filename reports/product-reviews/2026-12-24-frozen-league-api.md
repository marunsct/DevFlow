# league-api (ARM 185), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(10:16-14:59 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| league-api, run-df6195a2 | C, E | 9/9 | 6/6 | 8/8 | 0.5 (0.5) | 283 min (282 active) |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- The design review caught three errors in the table-ordering criterion before code: test rows the counting rules do
  not give, an ordering that contradicts its own setup, and a wrong final position for a team with no wins
  (DR-12 to DR-14).

## What did not

- AC-4 ships deferred: its locked test could not pass whatever was built, and after its repair the dispute again
  judged it wrong on its own judgement. The hidden tests still pass.
- Four locked tests on refusing a taken team name were moved under dispute.
- 13 defects were left open (5-run mean 2.6) and one fix was reverted; the suite is at 0.5 with arm A off.
- At 282 active minutes it was past the 240 green budget and not stopped (the budget is read only when work is handed
  on).

## Added value

A correct service; the design review did its job on a brief whose ordering rules are easy to get wrong.
