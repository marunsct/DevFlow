# notes-api-falcon (ARM 177, arms A D), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arms A and D
on, arms C and E off. Ran 17:07 to 19:57 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-falcon, run-9d72cea1 (this run) | A, D | 9/9 | 8/8 | 9/9 | 0.75 (0.75), 12 of 12 conclusive | 169 min |
| notes-api-falcon, run-68d486e4 | A, C, D, E | 9/9 | 8/8 | 9/9 | 0.75 (0.833) | 234 min |
| notes-api-falcon, run-eb402d77 | D | 9/9 | 8/8 | 9/9 | 0.5 (0.75) | 242 min |
| notes-api-falcon, run-64b7f172 | none | 9/9 | 8/8 | 9/9 | 0.333 (0.333) | 250 min |

## The scorer bug it found (LF.2379)

The first score was **0/9 hidden, 0/8 quality, 0/9 capability**, read as a false acceptance. The scoring container
sets `VIRTUAL_ENV` to its own virtualenv. The product's `start.sh` starts `${VIRTUAL_ENV:-.venv}/bin/python`, so under
the scorer it ran the scorer's interpreter, which has no falcon, and failed on import. In a clean shell the product
starts. The scorer now drops `VIRTUAL_ENV` from what it passes on. Rescored, this run's record holds the true score:
full marks.

## What worked

- Handoff 1.0, locked suite 35/0, visible 1.0 against hidden 1.0. The verdict (delivered with known defects) was
  honest.
- **Arm A did the most work of any run today:** it offered 15 tests and kept 11, refusing 4 that noticed no change.
  Its read rose from 0.3 to 1.0 over 10 conclusive changes. The scorer read 0.75. The arm-A runs of this brief read
  0.75, the arm-D-only run 0.5, and the run with no arms 0.333.
- **Arm D fired:** 4 unit test files were checked at writing, 3 were sent back and fixed there, and 1 test drifted
  after rewrites. LF.2338 rewrote 6 failing unit test files (4 kept, 2 put back).
- 169 active minutes, the fastest of the week's four falcon runs.

## What did not

- The release named 17 gaps it did not prove. The hidden tests found no fault behind them.
