# csvsum-cli (ARM 272, arm E), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), harness cba9b18e throughout. LF.2338 on; arm E on, arms
A, C and D off. Ran 20:16 to 21:31 JST. It started just after the model server was restarted.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| csvsum-cli, run-85677c96 (this run) | E | 9/9 | 6/6 | 6/6 | 0.75 (0.917), 12 of 12 conclusive | 75 min |
| csvsum-cli, run-80886bd8 | A, D, E | 9/9 | 6/6 | 6/6 | 1.0 (1.0) | 133 min |
| csvsum-cli, run-d2a49dcd | A, E | 9/9 | 6/6 | 6/6 | 0.333 (0.5) | 180 min |
| csvsum-cli, run-a9c7701c | C, D | 9/9 | 6/6 | 6/6 | 0.818 (1.0) | 403 min, failed |

## What worked

- Full marks on every hidden set, handoff 1.0, locked suite 37/0. The verdict (delivered with cuts) was honest.
- 75 active minutes, the fastest of the week's four csvsum-cli runs.
- LF.2338 rewrote 4 failing unit test files beside the green suite (2 kept, 2 put back). When the fixer said a locked
  test could not pass, the harness sent that judgement to the QA lead instead of letting the fixer rewrite the test.

## What did not

- The release named 23 gaps it did not prove. The hidden tests found no fault behind them.
