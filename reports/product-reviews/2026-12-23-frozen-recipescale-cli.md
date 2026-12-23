# recipescale-cli (ARM 39), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout (not mixed). LF.2338 on. Ran at
ten runs at once (21:34-23:33 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| recipescale-cli, run-d3bbc187 | C, D | 9/9 | 4/4 | 5/5 | 0.667 (0.667) | 119 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0, under two hours at full load.
- The design review caught a real parsing trap before any code: the contracted quantity pattern read the leading `1`
  of a mixed number (`1 1/2`) on its own; settled by DR-12.
- Arm D checked 2 test files at writing: one fixed there, one sent back.

## What did not

- Mutation 0.667 over only 6 conclusive changes (five-run mean 0.914), and the unit tests added nothing to it.
- One locked test (`non-quantified lines pass through unchanged end to end`) was reclassified under dispute; two
  defects were left open; three contract lines were not checked at release.
- Redundant reads 16.7% (five-run mean 4.4%).

## Added value

A correct CLI, quickly. Nothing new for the harness beyond the redundant-read rise.
