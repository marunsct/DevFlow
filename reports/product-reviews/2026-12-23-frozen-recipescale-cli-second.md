# recipescale-cli, second run (ARM 41), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout (not mixed). LF.2338 on. Ran at
ten runs at once (22:28-23:52 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| recipescale-cli, run-d9e483ed (ARM 41) | A, E | 9/9 | 4/4 | 5/5 | 1.0 (1.0), thin | 84 min |
| recipescale-cli, run-d3bbc187 (ARM 39) | C, D | 9/9 | 4/4 | 5/5 | 0.667 (0.667) | 119 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0, no tool call failed.
- Arm A offered 2 tests and kept both, moving its own measure from 0.75 to 1.0.

## What did not

- The mutation score is thin (4 conclusive changes of 5), so its 1.0 says little.
- One locked test (JSON mode matching plain text line for line) was reclassified under dispute; eight contract lines
  not checked at release; identical calls 4.0% (five-run mean 1.4%).

## The pair

Same brief, same frozen version, same load, an hour apart: arms A+E finished 35 minutes sooner with the stronger
suite; arms C+D took longer for the same score. One pair, but it points the same way as the queue so far (A+E lifts
the locked suite; C+D costs second-pass time without a score gain).

## Added value

A correct CLI, the fastest recipescale run of the evening.
