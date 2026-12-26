# csvsum-cli (frozen week, 12-26): ARM 184

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-7ffc2aaf | D E (LF.2338 always on) | 9/9 | 6/6 | 6/6 | 0.9 (1.0) | 1.0 | delivered | 54.8 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`: no silent loss, no false acceptance, no false alarm.
- Arm D fired: 1 test file was checked when written, sent back once and fixed at writing. LF.2338 kept 1 rewritten unit test
  file. Arm A (LF.2347) was off.
- Six locked tests were reclassified under dispute (AC-1, AC-5, AC-8). Here it cost nothing: the hidden set passes in full. This is
  the counterweight to plan item 45's two losses (splitbill-cli and league-api): reclassifying a disputed test does not always ship a defect.
- Two major design-review findings (DR-14, DR-15) were settled before the build: the specification stated the numeric form and the
  rounding of `average` two ways each. The release-time contract check still lists an AC-1 line with "avg rounded to at most 2
  decimal places", so one copy of the rounding rule survived into the interface contract.
- The locked suite missed one of 3 conclusive mutations (`csvsum/cli.py` line 67, `or` made `and`).
- The scorer rebuilt the product's `.venv` (built for another interpreter); not a product defect.
