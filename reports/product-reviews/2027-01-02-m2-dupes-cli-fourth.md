# dupes-cli, fourth run (Measure run 2, arm line 149), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Arms: unit-test repair (LF.2338) on, two-rounds stop off; 16:24 to 19:03 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| dupes-cli, run-e320a191 | 10/10 | 5/5 | 10/10 | 0.6 (0.7), 10 of 10 | delivered with known defects, under-claim | 158 min | 8 | 6 / 6 / 0 |

Earlier runs on this version: 10/10, 5/5 and 10/10 three times, in 66, 91 and 56 minutes; mutation 0.75, 0.667 and 0.833.

## What happened

- The product does everything the brief asks. The "known defect" it shipped with is not real.
- **Three findings that read single words out of their sentence cost about 36 minutes.**
  - 16:43 to 17:06 JST, two rewrites of the specification. One finding missed a capability called `conveys`, a verb from a success
    measure. The other called the size shown to people with one decimal "output a program reads", and came back after the
    specification had said that no program reads it.
  - 18:49 to 19:02 JST, a further plan and an escalation. The last check read "a family archive" as an action the user must have, and
    the out-of-scope list ("delete/move/archive") as the run putting it off. The README says plainly that this is not part of it.
- One locked test could not pass on any product: it called `sorted` with two arguments. The last review before the lock
  had named other faults of the same test, and the suite was locked with them. The dispute put the call right in
  24 seconds, after one fixer had tried to satisfy the test.
- The deliberate-change check found four of ten changes unnoticed by the locked suite; the harness's own check at release missed two of three.

## Features to improve

- M2.62 (new): count a word as a required action only where the sentence makes it one. 30 of the 71 workspaces kept have the
  "capability" finding.
- M2.21: do not lock a test the last review calls faulty.
- M2.20: low mutation scores of the locked suite, to total at the end.
