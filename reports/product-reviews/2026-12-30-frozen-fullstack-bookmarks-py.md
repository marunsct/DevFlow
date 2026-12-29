# fullstack-bookmarks-py (ARM 301), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 22:44
12-29 to 00:48 12-30 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-ae17b42b | E | 8/8 | 7/7 | 7/7 | 0.0 (0.333), 12 of 12 conclusive | 1.0 | delivered | 124 min |

The previous frozen run of this family (12-29, arms A C) was 8/8 7/7 7/7, mutation 0.417 (0.75), delivered, in
159 min.

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, false acceptance or
  false alarm. The verdict "delivered" is honest.
- The locked acceptance suite caught none of the scorer's 12 code changes; the project's unit tests caught 4. The
  scorer flags this as a regression (0 against a 5-run mean of 0.4). I checked whether the measurement itself was at
  fault and it was not. One change reversed the sort in an in-memory store that only the unit tests use, since the
  product stores in SQLite with `ORDER BY id DESC`. Others touched status messages on the page and a parent-directory
  flag that the suite's existing data directories never exercise. The rest are behaviour the locked suite does not
  pin. With arms A and C off in this run, nothing strengthened the suite before its lock.
- Seven review notes were open when the suite was locked. Among them:
  - no test proves the service binds 127.0.0.1;
  - refusals accept 400 or 422 with any body;
  - the second save never checks that the record has no tag;
  - the exact-tag filter is never tried against a tag that differs only in case or by surrounding spaces.

  The hidden sets pass on all of them.
- Design review left one major note open: the build-order and configuration sections still told the builder to mount
  the page at `/static`, the path the design's own decision record says breaks the page. The product mounts it at
  `/assets`, so the page works.
- One locked test (AC-11) was reclassified under dispute.
- Two development-only npm packages (parse5, tinypool) carry known advisories. They do not ship, and the release
  record says so.
- LF.2338 was not reached: no unit test file failed while the suite was green.
- The scorer also flags the tool failure rate (0.034 against a 5-run mean of 0.016).

## To improve (after the week)

- Nothing that cost score. The mutation result is one more measurement for arm A (suite strengthening before the
  lock), which was off here. The arms analysis already shows A raising mutation by about 0.12.
