# tipsplit-page (ARM 213), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 20:40 to 21:44 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tipsplit-page, run-62d1e6f4 | D, E | **9/9** | 5/5 | 6/6 | 0.917 (0.917) | 1.0 | delivered with known defects | 64 min |

## What happened

- 64 active minutes, none paused, no defect raised. Arm D checked its one unit-test file as written; it loaded and
  passed. No KPI past 1.5x its 5-run mean.
- Design review left one contradiction open (the specification says opposite things on an empty string for the bill).
- The known defects named at release: the contract's "Tip" and "Total" read as textboxes at a bare visit and were not
  found there, and a development-only `parse5` advisory that does not ship.

## The product as it stood

- Every hidden, quality and capability test passes; verdict honesty `ok`, no silent loss, false acceptance or false
  alarm. The locked suite caught 11 of 12 changes.
- Eight gaps were named at lock and left open, among them no test of an empty "Tip %" or "People", a message check that
  asks only for non-empty text, and no check that the message clears when the input becomes valid.
- Against the 12-28 run (C: 0/9 by a rig miss, failed on its budget after 611 wall minutes): this one delivered whole
  in 64.

## What follows

- Nothing new to file.
