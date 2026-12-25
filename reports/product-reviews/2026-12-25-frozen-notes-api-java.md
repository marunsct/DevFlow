# notes-api-java (ARM 107, arms A D E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms A, D and E
on, arm C off. Ran 15:38 to 17:12 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-java, run-9429510d (this run) | A, D, E | 9/9 | 8/8 | 9/9 | 0.75 (0.917), 12 of 12 conclusive | 94 min |
| notes-api-java, run-4a1cf1a9 (12-24) | A, E | 9/9 | 8/8 | 9/9 | 1.0 (1.0) | 256 min |
| notes-api-java, run-a0a86100 (12-24) | A, C | 9/9 | 8/8 | 9/9 | 1.0 (1.0) | 191 min |
| notes-api-java, run-58dffec6 (12-23) | C, D | 9/9 | 8/8 | 9/9 | 0.8 (0.8) | 263 min |

## What worked

- Full marks on every hidden set again. Handoff 1.0, locked suite 10/10, visible 1.0 against hidden 1.0. The verdict
  (delivered with known defects) was honest.
- 94 active minutes, the fastest of the week's four notes-api-java runs (the others took 191 to 263 minutes).
- **Arm D fired:** 4 unit test files were checked when written. 2 were sent back and 2 were fixed at writing; none
  failed to load.

## What did not

- **Arm A offered nothing.** It read the suite at 0.8 over 10 conclusive changes and offered no test, so the suite
  locked at that strength. The scorer read 0.75, below this family's 5-run mean of 0.91 (flagged as a regression),
  while the unit tests lifted it to 0.917. It judged 0.8
  strong enough. Arm A's threshold for offering tests goes into the arm read after the week.
- The release named 20 gaps it did not prove. The hidden tests found no fault behind them.
