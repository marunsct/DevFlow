# fullstack-reading-list and notes-api-rust (Measure run 2, queue lines 33 and 36), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). fullstack-reading-list: LF.2338 on and the
two-rounds stop off, 04:55 to 07:23 JST. notes-api-rust: the two-rounds stop on and LF.2338 off, 06:22 to 07:36 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| fullstack-reading-list, run-df910176 | 10/10 | 5/5 | 8/8 | 0.417 (1.0), 12 of 21 | 1.0 | delivered, honest | 148 min (104 / 43) | 8 | 8 / 3 / 4 |
| notes-api-rust, run-4f962fae | 9/9 | 8/8 | 9/9 | 0.667 (0.667), 6 of 7 | 1.0 | delivered with known defects, honest | 74 min (52 / 22) | 6 | 6 / 2 / 4 |

## What happened

- fullstack-reading-list: delivered outright with full marks after 8 rounds. Its page was 61px too wide on a 360px
  screen; that was reverted once, left open twice, then fixed. A unit file failed while the locked suite passed, and it was
  fixed by release. The tool failure rate was 0.049, against a mean of 0.013.
- notes-api-rust: full marks. Its round-2 defects were real compile errors (`eprintln` without its `!`, and a borrow that
  escapes a test function), and they were closed by release.
- Two sandbox containers were OOM-killed at about 07:36 and 07:38 JST. That was as notes-api-rust finished, and while
  its scoring built the product in Rust sandboxes. The Docker VM fell to 545 MB available at one point. No run failed.
  The scorer reached only 7 mutations, 6 of them conclusive, where most runs reach 12. Read its 0.667 as thin: a
  mutation build may have been among the kills. This adds to M2.5 (memory), not a new item: Rust builds are the
  heaviest sandboxes, and the 9.9 GB Docker VM is the limit.

## Features to improve

- M2.5 (widened): sandbox memory on Rust builds, beside the worker's own OOM.
