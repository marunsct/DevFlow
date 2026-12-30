# notes-api-csharp, wordstats-cli, roombook-api (Measure run 2, queue lines 17-19), 2026-12-30/31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 on in all three; the
two-rounds stop on only for roombook-api. Ran 22:22 to about 00:15 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| notes-api-csharp, run-1197c36f | 9/9 | 8/8 | 9/9 | 0.667 (0.833), 12 of 12 | 1.0 | delivered with known defects, honest | 106 min (80 / 27) | 8 | 4 / 3 / 1 |
| wordstats-cli, run-c87b105f | 8/8 | 6/6 | 6/6 | 0.833 (1.0), 6 of 7 | 1.0 | delivered with known defects, honest | 61 min (38 / 23) | 3 | 0 / 0 / 0 |
| roombook-api, run-ab41f096 | 10/10 | 5/5 | 6/6 | 0.25 (0.417), 12 of 12 | 1.0 | delivered with cuts, honest | 97 min (65 / 32) | 9 | 4 / 3 / 2 |

## What happened

- notes-api-csharp: full marks after 8 test rounds. The open items are an escalation (DR-10) and review notes on the
  locked suite: the list test never checks that nothing is missing, and the 404 cases use the hardcoded id 999999.
  The design review also left open a contradiction in the specification about which file may deal in status codes. The handoff states all of this, so the
  under-claim costs no score.
- wordstats-cli: no defect was raised, and the run finished in 61 minutes. But the release left 10 contract lines unchecked
  because the testing role is not allowed to run the product's own program ("'wordstats' is not permitted for role
  'testing_specialist'"). This is the same class as M2.1 (the start command refused), and it is added there.
- roombook-api: the RAM guard paused it once (0.7 min, 22:24 JST) and it was resumed. Full hidden marks, but the
  mutation score of 0.25 is a regression against a 5-run mean of 0.516. Two unit tests on unknown and very large room
  ids were set aside because they failed while the locked suite passed. The two-rounds stop was on, but as M2.4 says it
  cannot fire across attempts.
- Cached-token share: 0.71, 0.64 and 0.76.

## Features to improve

- M2.1 (widened): a product's own program in a contract line must be runnable by the testing role.
- Mutation strength on roombook-api: the locked suite kills 3 of 12 changes. It is one run, so it is filed as a recurring
  low-mutation note (as on page products), not a fix.
