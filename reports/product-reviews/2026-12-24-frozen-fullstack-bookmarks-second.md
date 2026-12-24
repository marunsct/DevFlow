# fullstack-bookmarks (third frozen run, ARM 166), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(16:00-20:30 JST). The file is named "-second" because it is the second fullstack-bookmarks review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active (paced) |
|---|---|---|---|---|---|---|
| fullstack-bookmarks, run-ac5f8f51 | A, D | 8/8 | 7/7 | 7/7 | 1.0 (1.0) | 270 (195) min |

## What happened

- **The product is correct, and the run failed on its budget.** At the hand-on from its milestone review to the
  technical lead, it had used 270 active minutes against 240 for a green brief, so no new work was started and the
  run was marked failed. The locked suite was 18 passed / 0 failed, and the hidden tests agree: 8/8, 7/7 and 7/7.
  The scored mutation is 1.0, the best of the three frozen fullstack-bookmarks runs.
- The budget stop cost the handoff: there is no README and no CI file (handoff 0.429), because release never ran.
- **The paced clock would have let it finish.** Replayed on this run's transcript, the clock built for item 20
  (LF.2371, not deployed) counts 75 of the 270 minutes as waiting on a model shared by ten runs, which leaves 195
  paced minutes. That is inside the 240-minute band. This is the fifth budget casualty this week with a correct
  product (after fullstack-bookmarks-py, csvsum-cli, shortlinks-api and CAP medium-1).
- Arm D (LF.2349) checked four unit test files as they were written. It sent three back, and one was fixed at
  writing. LF.2338 rewrote two failing unit test files; one rewrite was kept and one was put back. Arm A was not
  reached, because the run never got to its last lock.

## Against the other frozen fullstack-bookmarks runs

run-60c4aa8f (no arms, 149 min) scored 0.417 (0.917) and run-94b53e07 (arms A, C, D and E, 233 min) scored 0.75
(0.917). Both delivered.
