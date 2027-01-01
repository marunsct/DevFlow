# shortlinks-api (Measure run 2, arm line 98), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). LF.2338 on, the two-rounds stop off.
Not paused. 20:38-21:58 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| shortlinks-api, run-533bea8b | 8/8 | 4/4 | 7/7 | 0.714 (0.857), 7 of 8 | delivered, honest | 79 min | 3 | 0 / 0 / 0 |

## What happened

- Full marks with no defect raised and nothing left open at release. The locked suite passed 24 of 24.
- It took 79 active minutes against 64 for the run reviewed earlier today. All of the rework came from two further sets
  of work orders: refusing an invalid `code`, and deciding between 404 and the redirect in one step with the count.
- The scorer flags the mutation score against a mean of only two runs, with seven changes measured. That is too few to
  call a fall.

## Features to improve

- None specific to this run.
