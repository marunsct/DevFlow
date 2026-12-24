# signups-api (ARM 66), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:21-10:11 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| signups-api, run-3ea092ce | A, C, D, E | 10/10 | 6/6 | 10/10 | 0.667 (0.667) | 230 min |

## What worked

- Full marks on every hidden set, and handoff 1.0. The family's earlier frozen run was a false acceptance at 9/10;
  this one is not.
- Arm A offered 13 tests before the last lock and kept 10 (3 quoted nothing, 1 changed the product). On its own measure
  the suite went from 0.5 to 0.9 of 10 conclusive changes, the ninth such lift tonight. The scorer's final mutation
  read, on its own changes, is 0.667.
- Arm D checked 7 unit test files at writing; 2 were sent back and both fixed there.

## What did not

- A security finding rated high was still open at release: the Dockerfile runs `.venv/bin/python`, but the image
  installs into the system interpreter, so the container would not start. `start.sh` on the host is right. A gating
  finding left open at release happened in 5 of the week's 66 scored queue runs, with and without arm C.
- One locked test (a cancel by someone not signed up) was moved under dispute.
- A change at `main.py` line 207 went unnoticed by the locked suite.

## Added value

A correct service; arm A again strengthened the suite. The container path the plan listed does not work.
