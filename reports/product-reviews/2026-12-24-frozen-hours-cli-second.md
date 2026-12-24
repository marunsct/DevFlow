# hours-cli (third frozen run, ARM 157), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(15:26-17:10 JST). The file is named "-second" because it is the second hours-cli review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| hours-cli, run-228de477 | C, E | 9/9 | 6/6 | 8/8 | 0.833 (1.0) | 104 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0. The locked suite was 8 passed / 0 failed.
- It took 104 active minutes, the fastest of the three frozen hours-cli runs (the others took 215 and 132).
- LF.2338 rewrote two failing unit test files beside a green suite. One rewrite was kept and one was put back.

## What did not

- The design review left three major contradictions in the specification open through an escalation (DR-17): the
  bad-`--month` failure, a second positional argument, and AC-16's fixture. All three are stated two ways. The
  product passed every hidden test regardless, so the escalation cost time, not score.
- The release itself found that the locked suite missed one product change (`<` made `>=` in `src/cli.js`). That
  matches the scored mutation of 0.833 without unit tests, against 1.0 with them. Arm A, which strengthens the suite
  at lock, was off in this run.
- One unit test was set aside at release, and one fix was reverted (a 5-run mean of 0.4).

## Against the other frozen hours-cli runs

run-2bb82e7f (no arms) scored 0.75 (1.0) and run-b61817c7 (arms A, C, D and E) scored 0.917 (0.917). All three are
9/9, 6/6 and 8/8.
