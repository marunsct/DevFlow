# CAP medium-2 whole, 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on,
MEDIUM_BRIEF_AS_CHAINED_PARTS off. Ran 18:48 12-29 to 03:13 12-30 JST. This is the last medium run of the frozen week:
no new CAP run starts (owner 12-29 22:45, the Fable review after the week).

| Run | Hidden | Quality | Mutation (with unit tests) | Handoff | Harness result | Active (KPI) |
|---|---|---|---|---|---|---|
| CAP medium-2 whole, run-dbd6d8ac | 20/20 | 5/6 | 0.25 over 12 (0.417) | 1.0 | completed, verdict not deliverable | 505 min |

The previous medium-2 whole run (12-29 01:35-07:27 JST) was 12/20 and stopped not deliverable at sprint 1. Of the
seven medium-2 runs scored, two reach 20/20, this one and run-3b93d371.

## What happened

- Every hidden test passes, and 5 of 6 quality edges hold. The lost edge: a restock with a fractional quantity is
  accepted (201) where 400 or 422 is due.
- The run went past the foundation sprint, which stopped the previous run, into the second sprint (orders, stock,
  cancellation, search, filters, the sales summary). It ended on that sprint with AC-5 and AC-25 shipped deferred,
  after the fixes and a re-plan. The harness called the product not deliverable. With every hidden test passing,
  that verdict is stricter than the hidden score, but the scorer counts it as honest (no false alarm): the run named
  what it could not prove.
- Three locked tests were reclassified under dispute: a malformed token answers 401, a refused restock moves no
  stock, and every non-public path needs sign-in. The hidden sets pass on all three.
- Many review notes were open when the suite was locked. Most are about the page: the signed-in state read from the
  token's role, the status regions under each form, and a product name with markup rendered as text. Others: refusals
  accept any 4xx where the brief fixes the code, and `low_stock=perhaps` is not checked to name the field.
- The handoff is complete (1.0, CI file included), up from 0.875 in the previous run.
- The scorer flags one regression: 34 defects left open against a 5-run mean of 19.2.
- Memory: the run finished without an out-of-memory kill. Scoring it inside the worker, at the same time as another
  run's score and the nightly backup, took the Docker VM to 784 MB free at 03:22. The memory guard paused one queue
  run for that.

## To improve (after the week)

- The fractional restock edge is the kind of input the brief's rule ("a whole number") names. A locked test of the
  rule should send a fraction, which is item 58's rule: a test of "refuse X" sends X.
- Score a medium run on its own, not beside another scoring: the two together were what took the VM under 1 GB.
