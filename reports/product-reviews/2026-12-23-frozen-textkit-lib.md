# textkit-lib (ARM 38), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout (not mixed). LF.2338 on. Ran at
ten runs at once (21:23-22:26 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| textkit-lib, run-0c20098e | A, C, D, E | 8/8 | 7/7 | 7/7 | 1.0 (1.0), thin | 62 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0, no defect left open, two sprints and a release.
- 62 minutes of wall time: the fastest of the 29 frozen-week runs with records (next accesslog-cli, 89 min), with
  every arm on and ten runs sharing the server.

## What did not

- The mutation score is thin: only 2 conclusive changes of 2 tried, so its 1.0 says little.
- Eight completion notes remain: two contradictions in the specification an escalation left open (third-party runtime,
  a test function), two settled by design records, three assumptions at intake (non-ASCII in `slugify`, word bounds in
  `title_case`, packaging), and seven interface-contract lines not checked at release. None cost a hidden test.

## Added value

A small library built right first time, quickly, with all four arms on: nothing for the harness to learn from it
beyond that the small-library path is healthy under full load.
