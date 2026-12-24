# roombook-api (third frozen run, ARM 83), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(14:42-21:32 JST). The file is named "-second" because it is the second roombook-api review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| roombook-api, run-f49eeea1 | D | 10/10 | 5/5 | 6/6 | 0.083 (0.25) | 409 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 13 passed / 0 failed.
- Arm D (LF.2349) checked two unit test files as they were written. It sent both back, and one was fixed at writing.

## What did not

- **The release said "not deliverable" over the run's own log files (a false alarm).** The product's unit tests
  write `startup-test-*.log` into the project folder, and each log carries the harness's `.agent-home` path. The
  release check read the logs as the product depending on the harness's folder, and that was its only completion gap.
  Earlier, the testing stage had tried to delete those logs 14 times and was refused each time as "product code"
  outside its files. Filed as plan §3.00 item 31.
- **A real defect shipped as known.** The README's start line `sh start.sh` exits at once unless `DATA_DIR` is set.
  The hidden tests set it, so the score does not show it.
- **Mutation 0.083 (0.25 with unit tests), the weakest suite this week on this family.** The others scored 0.5 and
  0.917. Arm A was off.
- **409 active minutes.** It was by far the longest of the three, with the highest tool failure rate (7.8%), many
  repeated reads and five defects left open. LF.2338 rewrote four failing unit test files, and all four were put back.
  It finished without a budget stop. I did not check which band its brief is held to.

## Against the other frozen roombook-api runs

run-4b7d8091 (no arms, 119 min) scored 0.5 (0.75), and run-520aca7a (arms A, C, D and E, 161 min) scored 0.917
(0.917). All three are 10/10, 5/5 and 6/6.
