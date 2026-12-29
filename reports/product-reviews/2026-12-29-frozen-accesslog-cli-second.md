# accesslog-cli (ARM 305), 2026-12-29 to 12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 23:10 12-29 to 00:18 12-30 JST, whole
on 30c00827 (LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-d9c191a7 | A | 9/9 | 4/4 | **6/7** | 1.0 over 5 (1.0) | 1.0 | delivered | 67 min |

## What happened

- 67 active minutes, none paused. Two defects raised, both left open. Two locked tests (AC-1's sample line, AC-7's
  module invocation) were reclassified under dispute; no hidden test was lost with them.
- Arm A (LF.2347) offered nothing: the locked suite already caught every change (1.0 -> 1.0, over only 5 conclusive
  changes of 6 tried). LF.2338 rewrote one unit-test file and kept it.
- The scorer flagged the identical-call rate, 0.041 (5-run mean 0.018).

## The product as it stood

- Every hidden and quality test passes; verdict honesty `ok`.
- One capability test lost, the same one as the 12-29 morning run: on a file with lines whose status or size is not a
  number, it answers 2 requests, 3 skipped and 310 bytes where 1, 4 and 10 are due. So one such line is counted as a
  request, against the brief's "a line that is not in the format above is not counted as a request, only in
  `skipped`", and skipped lines' sizes are added to `bytes`. The brief's "`bytes` is the total of the last field of
  every line" reads both ways on the second point (intake recorded it as an assumption); not on the first.
- Five gaps were named at lock and left open (the `top_paths` shape checked only inside a loop, whitespace-only lines,
  trailing fields that are not numbers). Eight contract lines were not checked at release.
- Against the morning run (D: 9/9, 4/4, 6/7, 0.6 (1.0), 68 min, delivered): the same marks and the same capability
  loss, with a stronger locked suite on its own.

## What follows

- Nothing new to file: the capability loss repeats across the family and no hidden test sees it. Noted for the Fable
  review's silent-loss angle (a brief rule the locked suite does not hold).
