# notes-api-js (ARM 295), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 11:01 to 13:30 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-js, run-0a0f3084 | C, D, E | 9/9 | 8/8 | 9/9 | 0.5 (0.833), 12 of 13 conclusive | 1.0 | not deliverable (false alarm) | 149 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check, yet the run shipped "not deliverable";
  the scorer marks a false alarm.
- The only blocking finding was the release's edge probe: `POST /notes` with `body` a list or an object was answered
  201 and stored as `""`. The brief types `body` as a string, so this is a real but minor robustness gap. A code
  review had raised it as a major; an escalation (DR-16), after the sprint was re-planned twice, left it open.
- The scorer flags process regressions against the 5-run mean: 5 fixes reverted (0.2), 4 defects left open (0.2),
  identical call rate 0.036 (0.003), redundant read rate 0.109 (0.035), acceptance mutation 0.5 (0.75).
- LF.2338 rewrote one unit test file beside the green suite, kept. Arm D checked 2 test files at writing; none failed.
- One locked test (AC-15, refuses to start without `DATA_DIR`) was reclassified under dispute.

## Filed

Item 49, second case (a wrong-type value coerced to empty, with nothing else wrong, blocks release).
