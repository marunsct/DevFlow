# signups-api (ARM 128), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 12-28 20:24 to
12-29 01:29 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| signups-api, run-c5abc73e | D | 10/10 | 5/6 | 9/10 | 0.083 (0.667) | 1.0 | delivered | 305 min |

## What happened

- Every hidden test passes. The verdict "delivered" is a silent loss: a quality test fails, and nothing in the run
  named it.
  - Quality: someone who cancels and signs up again is refused with 409. The test expects them back on the waiting
    list at the back.
  - Capability: cancelling an already-cancelled sign-up answers 200. The test expects a refusal.
  - At intake, "may someone who cancelled sign up again?" was settled "as the brief states it, nothing added".
- An escalation left a design-review contradiction on "UNIQUE" open. The specification's domain model keeps a
  cancelled row, never deleted, under `UNIQUE(workshop_id, name)`. That bears on the refused re-sign-up; the
  recorded text is cut off before it says what follows.
- The scorer's mutation score with the locked suite alone is 0.083, against a 5-run mean of 0.683. The run's own
  check found three changes in `errors.py` (lines 78, 94, 96, `==` made `!=`) that no test noticed.
- Arm D (LF.2349) checked 3 test files as they were written. All 3 were sent back and fixed at writing.
- The suite was locked with five review findings on its tests still open (AC-4, AC-6, AC-7, AC-8, AC-9).
- Two locked tests were reclassified under dispute (AC-9, AC-10).

## Filed

Nothing new.
