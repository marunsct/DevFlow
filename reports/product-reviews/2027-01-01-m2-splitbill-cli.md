# splitbill-cli, second run (Measure run 2, queue line 59), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms off. 05:25-06:1x JST, not
paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-b13c8d79 | 10/10 | 4/4 | 7/7 | 0.833 (1.0), 12 of 12 | delivered with known defects, honest | 51 min | 3 | 1 / 0 / 1 |

## What happened

- Full marks in 51 active minutes, with a strong locked suite (mutation 0.833).
- It was delivered "with known defects" for points that cost no score:
  - one locked test reclassified under dispute (AC-3, equal split whatever the comma spacing);
  - a design point left open by escalation (the specification describes the acceptance test two ways);
  - a major milestone finding: two of the five unit test files the sprint scope names are not on disk.
- The interface line for AC-8 (`npm run test:acceptance` exits 0) was not checked at release, because it runs the
  locked suite itself. Here it was only noted; on hours-cli the same kind of criterion (one about the test suite,
  M2.10) was tested inside the suite and cost the verdict.

## Features to improve

- None new. The missing unit test files the sprint named are worth counting with the recurring notes.
