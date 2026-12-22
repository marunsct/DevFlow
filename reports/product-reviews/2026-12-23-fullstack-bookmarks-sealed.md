# fullstack-bookmarks, 2026-12-23 (shakedown, sealed)

run-5a21f341, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Sealed (U2), with arms A, C, D, E and LF.2338 on.
Started 04:04 JST, finished about 07:25 JST, wall about 200 minutes. Mixed versions (the 04:48, 06:03 and 07:28
deploys).

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 8/8 | 7/7 | 7/7 | 0.33 (0.67 with unit tests) | all present | none |

## What worked

- The first full-stack product built sealed (page, service, npm installs through the egress proxy) passes every
  hidden, quality and capability test. The verdict "delivered" was honest.
- **Arm A worked hardest here.** The locked suite missed 7 of 10 changes (0.3). In 4 rounds the writer offered 4
  quoted tests, all kept, and the step's score rose to 0.7. Its record was written (LF.2365), and it is read as fired.
- Arm D sent a unit test file that failed at writing straight back to its writer. A locked test no product could
  pass was found, repaired and locked again.

## What did not

- **The suite stayed weak by the scorer's measure: 0.33.** Arm A's 0.7 is on its own 10 changes; the scorer tries
  others. The full-stack suite started far weaker than the service suites (0.3 against 0.5 to 1.0).
- The strengthening cost about 30 minutes of wall time, mostly model calls of 60 to 90 seconds shared with five other
  runs: its own record says 207 seconds of work.
- One locked test on the tag filter was reclassified under dispute. 6 defects were left open against a mean of 2.6.

## Added value

A correct full-stack product built entirely in sealed containers. It shows that arm A's gain on its own changes
(0.3 to 0.7) need not carry over to the scorer's changes; the frozen week's paired runs will show whether it does.
