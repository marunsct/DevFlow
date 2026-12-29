# numerals-lib (ARM 231), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 16:05 to 19:28 JST. Mixed versions:
built on cba9b18e, failed 17:23, resumed 18:47 on 30c00827 (LF.2381).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| numerals-lib, run-376b10a2 | A, C | **8/8** | 6/6 | 6/6 | 1.0 over 12 (1.0) | 1.0 | delivered with known defects | 50 min |

## What happened

- At 17:23 the run failed in its first acceptance review: `prompt has 303776 tokens with a context size of 170000`.
  Its suite is parametrized over the whole range 1..3999, and 8,077 of those tests failed at once against the first
  build; the review request listed every one. LF.2381 (a suite summary lists 20 failed tests per criterion and counts
  the rest) was built, tested on both suites and deployed at 18:47; the run resumed from its checkpoint, passed that
  review and completed 41 minutes later. This is the fix's first measured effect: a run that had failed delivered.
- 50 active minutes of 134 on the wall clock; 84 were the failed gap before the deploy. The scorer flags six model errors
  (5-run mean 0), the 400 refusal among them, and the tool-failure rate (0.023 against 0.012) as regressions.
- Arm A (LF.2347) offered nothing to strengthen: the locked suite already caught every change (1.0 -> 1.0).
- Scoring ran past its 30-minute limit in the mutation step: each of 12 changes re-runs the 12,000-test suite. The
  mutation process finished on its own in the worker and the quality and KPI records were written after it; the
  hidden score was not run twice.

## The product as it stood

- Every hidden, quality and capability test passes, against 7/8 for the 12-28 run, which lost a mixed-case numeral
  (`from_roman("MmXxIv")` answered 1014). Verdict honesty `ok`, no silent loss, false acceptance or false alarm.
- The locked suite caught all 12 conclusive changes. Its known gaps, named at release: AC-2 and AC-4 assert only that a
  `ValueError` is raised, never the exact messages the specification fixes; AC-3 checks `isinstance(result, int)`,
  which a `bool` passes; AC-7's `pytest` command exited 2 at release, not 0. Design review left five contradictions in
  the specification open (no configuration files against a shipped test file and a pytest install).

## What follows

- Nothing new to file. LF.2381 is confirmed on the run that showed the failure.
