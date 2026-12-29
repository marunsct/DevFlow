# notes-api-csharp (ARM 296), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 22:07
12-29 to 00:47 12-30 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-csharp, run-c3fae179 | A, C, D | 9/9 | 8/8 | 9/9 | 1.0 (1.0) over 5 conclusive of 8 | 1.0 | delivered with known defects | 159 min |

The previous frozen run of this family (12-28, arms A D E) was 9/9 8/8 9/9, mutation 0.583 (0.917), delivered with
cuts, in 407 min.

## What happened

- The product passes every hidden, quality and capability test, and the locked suite killed every conclusive
  mutation. The run took 159 active minutes, against 407 for the previous run of the family.
- The verdict is honest about what is wrong: the unit test project did not compile at release ("Unit tests: 0 of 1
  pass (no unit report)"). The sprint was re-planned once and closed on "every acceptance test due passes and only
  the unit tests fail".
- A code review's major finding stayed open after the escalation. The batch meant to fix the compile errors changed
  only test files and three scratch files, not `Program.cs`. The product still built and started, so the errors the
  review named were in what the unit project needed from the app, not in the service itself.
- Arm A (LF.2347) offered nothing before the last lock (0 offered). Seven review notes were still open when the suite
  was locked, among them:
  - start.sh is only tested on a fixed port, so a product that ignores `PORT` would pass;
  - nothing checks the service listens only on 127.0.0.1;
  - no title with surrounding whitespace is sent, so a product that trims accepted titles would pass;
  - nothing checks that a new note after a restart takes an unused id.

  The hidden sets pass on all of them. One of them (no id reuse after a restart) is a hidden capability test, and it
  passed.
- Arm D (LF.2349) checked 1 test file at writing: 2 did not load, 1 was sent back, 1 was fixed at writing.
  LF.2338 rewrote a failing unit test file on its own and put it back (0 kept).
- One locked test (AC-16) was reclassified under dispute. Design review left seven contradictions in the specification
  open (DR-14), all wording clashes between sections. The hidden sets pass on all of them.
- The scorer flags two regressions: the identical-call rate (0.079 against a 5-run mean of 0.040) and one reverted
  fix (against a mean of 0.2).

## To improve (after the week)

- A unit test project that does not compile is a known defect in every C# run that hits it. Here the fix batch
  that named the compile errors went to the tests rather than to the app's entry point, and a review finding of "this
  work order was not carried out at all" was still open when the remediation attempts ran out. Filed as plan item 62:
  such a finding sends the same order back before the next attempt is counted.
