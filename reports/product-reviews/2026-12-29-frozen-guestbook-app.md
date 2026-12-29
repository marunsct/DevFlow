# guestbook-app (ARM 154), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 06:16 to 11:17 JST
(paused with every other run from 10:11 to 10:28 JST on the owner's word).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-2db91ab3 | C | 9/9 | 4/4 | 7/7 | 0.417 (0.833), 12 of 16 conclusive | 1.0 | delivered | 283 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- LF.2338 fired: three unit test files rewritten beside the green suite, 2 kept and 1 put back.
- One locked test (AC-7, no entry added when a name or message is refused) was reclassified under dispute.
- At release `start.sh` was given the packs' `DATA_DIR` default, since the product reads `DATA_DIR` and its own start
  file set none.
- An escalation left six design-review contradictions in the specification open; none cost a hidden test.
- The acceptance suite was locked with one locator a person cannot see (`#entries-list`).
- The acceptance mutation score is low (0.417); the unit tests lift it to 0.833.

## Filed

Nothing new.
