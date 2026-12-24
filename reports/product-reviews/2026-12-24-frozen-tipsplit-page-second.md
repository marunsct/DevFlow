# tipsplit-page (third frozen run, ARM 237), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(13:47-16:10 JST). The file is named "-second" because it is the second tipsplit-page review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| tipsplit-page, run-c414c294 | A, C, D | 9/9 | 5/5 | 6/6 | 0.583 (0.667) | 143 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 11 passed / 0 failed. The
  verdict was "delivered with known defects", which the score does not contradict.
- Arm D (LF.2349) checked one unit test file as it was written, sent it back once, and it was fixed at writing.
  Arm A offered one test at the last lock and it was kept. By the arm's own measure that raised the suite from 0.9 to
  1.0 over 10 conclusive changes of 10.

## What did not

- **Mutation 0.583 (0.667 with unit tests), the lowest of the three frozen tipsplit runs.** The other two scored
  0.833 and 0.75. The scored mutation (12 changes, measured after release) and arm A's measure at lock (10 changes)
  are different measures, and I did not find why they disagree this much. One locked test (AC-4, invalid input
  leaves the results empty) was reclassified under a dispute after lock, which may have weakened the suite.
- **Nine defects left open (a 5-run mean of 0.2).** One unit-test defect, which asked for the package's test script
  to also run the browser specs, came back over two rounds. Each fixer changed nothing, and the run escalated it as
  "only the unit tests fail". The product was not harmed, but the defect looks mis-aimed: a browser suite has its
  own command. That costs fix rounds, not score.
- The release says the README names no line that starts the product, yet handoff scored 1.0. The release's
  stranger replay and the score's handoff check read the README differently. This is worth a look after the week.

## Against the other frozen tipsplit runs

run-a6f12b05 (arms A and E) and run-9fda3c86 (arms C and D) both scored 9/9, 5/5 and 6/6. Every tipsplit run this
week passes the hidden tests. They differ only in mutation and in fix effort.
