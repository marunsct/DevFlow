# notes-api-ruby (ARM 90, arms A C E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms A, C and E
on, arm D off. Ran 15:05 to 19:14 JST beside four to eight other runs.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-ruby, run-1897d267 (this run) | A, C, E | 9/9 | 8/8 | 9/9 | 0.083 (0.417), 12 of 12 conclusive | 249 min |
| notes-api-ruby, run-093024e1 | A, C, D, E | 9/9 | 8/8 | 9/9 | 0.75 (0.75) | 245 min |
| notes-api-ruby, run-62beeabf | none | 9/9 | 8/8 | 9/9 | 0.333 (0.833) | 274 min |

## What worked

- Full marks on every hidden set and handoff 1.0. The locked suite was 15/0, and the verdict (delivered with cuts) was
  honest.

## What did not

- **Mutation 0.083, the week's lowest for this family** (5-run mean 0.6). Arm A read the suite at 0.1 (9 of 10 changes
  unnoticed) and offered no test. Its reason was measured, not guessed. It ran each change through a scratch probe and
  showed that the changes sit in a base class the product never serves: the served subclass carries its own copy of the
  same settings and helpers. So the low score measures **dead, duplicated product code**, not a weak suite. No review
  raised the duplicate. It is filed under plan item 24.
- **LF.2338 fired 17 times** (4 kept, 13 put back). The fixer rewrote the same regression spec file round after round
  until the harness stopped re-asking for an unchanged rewrite. That accounts for much of the 249 minutes.
- The release named 15 gaps it did not prove. The hidden tests found no fault behind them.
