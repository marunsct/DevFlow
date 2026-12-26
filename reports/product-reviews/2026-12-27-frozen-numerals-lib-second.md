# numerals-lib, second run (frozen week, 12-27): ARM 180

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| numerals-lib, run-8c1ff690 | D E (LF.2338 always on) | 8/8 | 6/6 | 6/6 | 0.917 over 12 (1.0) | 1.0 | delivered | 60.5 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- **A harness defect shipped in the product (plan item 48):** `numerals-project/requirements.txt` is 845 bytes of the
  model's own prose explaining that the file must not be created. The work order listed the path only so its Done
  criteria could prove it absent; drafting asked for it anyway, the model replied with no fenced block, and the drafter
  took the whole reply as the file. The scorer's `pip install -r requirements.txt` failed on it (the scorer's note in the
  bench record carries the tail of that error). The product needs no packages, so no hidden test was lost.
- One locked test case was reclassified under dispute (`test_ac6_from_roman_rejects_those_forms_in_any_case[Iii]`). It
  cost nothing: the hidden set passes in full.
- Arm D (LF.2349) checked 1 test file at writing; nothing was sent back. Arm A (LF.2347) was off; LF.2338 was not reached.
- Four design-review contradictions (version marker, packaging metadata twice, a custom exception) were left open by escalation.
