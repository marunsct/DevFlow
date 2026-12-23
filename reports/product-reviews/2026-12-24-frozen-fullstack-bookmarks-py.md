# fullstack-bookmarks-py (ARM 49), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); b8430861, then c25e5891 from 02:18 JST
(`mixed_versions`). LF.2338 on. Ran at ten runs at once (00:49-05:14 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-e7e6d72d | C, D | 8/8 | 7/7 | 7/7 | 0.25 (0.667) | 0.75 | 264 min |

## What happened

The product was correct: every hidden, quality and capability test passes. The run still ended failed. It reached 260
active minutes against the 240-minute budget for a green brief, so no new work was started after security review.

Most of the time went to waiting on the model. It was busy for 91% of the run, at 45 output tokens a second per call,
because ten runs shared one server. 670k output tokens at that speed take about 250 minutes on their own. The budget
counts time queued behind other runs as the run's own work. Filed as item 20; it is one run in 63 this week, so no
deploy.

## What did not

- A weak locked suite: 0.25 of the planted bugs caught on its own, 0.667 with the unit tests.
- Handoff scored 0.75. The run stopped before release, so the release step never checked the documents.
- Planning took 55 minutes of model time. The architect made 37 calls.

## Added value

A correct product thrown away by the clock, not by its quality. The budget needs to measure the run, not the load.
