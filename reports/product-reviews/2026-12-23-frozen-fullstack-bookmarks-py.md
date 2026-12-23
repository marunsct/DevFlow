# fullstack-bookmarks-py (ARM 1), 2026-12-23

run-afc881a3, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version). Queue line 1:
arms A and E on, C and D off; LF.2338 on. Started 08:50 JST, finished 11:30 JST, wall 160 minutes.

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 8/8 | 7/7 | 7/7 | 0.75 (unit tests add nothing) | all present | none |

## What worked

- The Python full-stack product (page and service) built sealed passes every hidden, quality and capability test.
- **Arm A:** the suite missed 6 of its 10 changes (0.4); 8 tests offered, 6 kept, 2 noticed no change; its own score
  rose to 1.0. The scorer measured 0.75, against 0.833, 0.583, 0.583 and 0.167 in the family's last four runs.
- LF.2338 rewrote one failing unit test file beside a green suite and kept it.

## What did not

- Two locked tests were reclassified under dispute (the tag filter and the refusal of a bad title or URL); the tag
  filter was disputed in the shakedown's fullstack-bookmarks run too.
- A development-only dependency carries a known advisory; it does not ship.
- 160 minutes, longer than the service families; most of it the page's fix rounds, where the fixer reached its
  model-call limit and its web lookup searched with the harness's own words (filed item 7).

## Added value

A correct full-stack product, and with arm A on the scorer's mutation sits in the upper half of its family's range.
