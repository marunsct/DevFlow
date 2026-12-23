# hours-cli (ARM 44), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483, then b8430861 from 00:35 JST (LF.2369;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (22:56-01:07 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| hours-cli, run-b61817c7 | A, C, D, E | 9/9 | 6/6 | 8/8 | 0.917 (0.917) | 132 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0, no tool call failed.
- The locked suite caught 11 of 12 changes (0.917, shared with two runs; three scored 1.0, two of them over four or fewer changes). Arm A offered 3 tests and kept
  all 3, its own measure 0.9 to 1.0; arm D checked 4 test files at writing and sent 3 back.

## What did not

- At release `npm link` (AC-7, the install line the contract names) exited 226, so the contract line did not hold;
  eight more contract lines were not checked at release.
- One locked test (`--client` counts only that client) was reclassified under dispute; one fix was reverted; two
  defects left open (five-run mean 1.2).

## Added value

A correct Node CLI with every arm on and a strong suite.
