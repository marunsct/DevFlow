# tipsplit-page (ARM 124), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 10:15 to 20:26
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tipsplit-page, run-8ef74567 | C | 0/9 (rig miss) | 0/5 | 0/6 | 0.5 (0.5) | 0.833 (no CI file) | failed: not deliverable (budget) | 383 paced (611 wall) |

## What happened

- **Failed on the whole-run budget** (plan item 20, eighth case). The run stopped at 383 paced active minutes against
  379 for an amber brief, with 228 of 611 wall-clock minutes spent waiting on the model. Its locked suite stood at
  52/52 at the milestone review.
- **The scorer could not find the page** ("rig could not find a field labelled Bill"), so every hidden set reads 0 as
  a RIG MISS, not a loss.
  - The run's custom setup declared `index.html` as a file the harness keeps, so no work order could change it. The
    page was built in `page.html`, and `index.html` shipped as the 44-line placeholder.
  - The README tells a person to open `index.html`. The milestone review found this and it was made a note. Filed as
    plan item 55.
- **Most of sprint 2 was lost to a broken shared test line.** 17 of 18 failing locked tests stopped at
  `page.spec.js:59`, which passed an undefined label to `getByText` and threw before the page was consulted. The
  run's fixer proved it with a probe. The fixers rewrote the product several times, and the defect stayed open over
  rounds 0 and 2. After the re-plan the rewritten suite passed 52/52. Same family as plan item 52.
- The scorer flags 24 defects left open, against a 5-run mean of 3.4.

## Filed

- Plan §3.00 item 55: a kept file a person opens is the product's, not the harness's.
- Plan §3.00 item 20: eighth case of the budget stopping a run with its locked suite green.
