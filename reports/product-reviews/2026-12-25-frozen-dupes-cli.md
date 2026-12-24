# dupes-cli (ARM 173), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(20:32 12-24 to 01:09 12-25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| dupes-cli, run-eca22947 | A, D | 10/10 | 5/5 | 10/10 | 0.75 (0.917) | 1.0 | 277 min |

## What worked

- Full marks on every hidden set, locked suite 47/47, handoff 1.0, verdict honest (delivered with cuts).
- Arm A offered 4 tests and kept all 4; its own read rose from 0.7 to 0.8.
- Arm D sent one unit test file back at writing, and it was fixed there.

## What did not

- **No mutation score at first:** one of the product's tests made a file unreadable to check the error for it and left
  it under `.agent-home/tmp`; the scorer's copy of the workspace failed on it. Fixed in the scorer (LF.2375, scoring
  only); the mutation step was run again on its own and read 0.75 (0.917 with the unit tests).
- One locked test was reclassified under dispute (a path that is not a folder stops with a short error).

## Added value

A correct CLI whose own test exposed a scorer bug, now fixed.
