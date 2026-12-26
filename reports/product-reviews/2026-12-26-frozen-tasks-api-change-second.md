# tasks-api-change, second run (frozen week, 12-26): ARM 252

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tasks-api-change, run-467d7dec | A C D (LF.2338 always on) | 15/15 | 7/7 | 7/7 | 0.917 over 12 (0.917) | 0.875 (no CI file) | delivered_with_known_defects | 67.9 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`: the known defects were declared, and none of them
  is a lost hidden test.
- What made it "with known defects": at release the contract line `python3 -m pytest -> exit 0` exited 1, a [major] milestone
  finding about the sprint's own test suite was recorded as minor and stayed open, and two design-review contradictions
  (`start.sh` scope, the test temp directory) were left open by escalation.
- The release gave `start.sh` the pack's `DATA_DIR` default because the product read `DATA_DIR` and its own `start.sh` set
  none. The product serves through a development server (`http.server`).
- Arm A (LF.2347) was reached and offered nothing (0 offered; its pre-lock read was already 1.0 over 10 conclusive). Arm D
  (LF.2349) and LF.2338 were not reached.
- The morning run of this family (run-d0633011, arm E) also scored 15/15 and was `delivered`. The two runs differ in arms and
  in verdict, but one pair does not say which arm, if any, made the difference.
