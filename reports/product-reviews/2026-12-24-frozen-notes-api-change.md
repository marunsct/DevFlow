# notes-api-change (ARM 91), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(09:45-11:36 JST). The first line taken after the queue was reordered for balance.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-change, run-5cde9615 | A, C, E | 14/14 | 8/8 | none for this family | 1.0 (1.0) | 111 min |

## What worked

- Every hidden and quality test passed, and the locked suite caught every conclusive change (12 of 15 tried).
- A change brief on an existing service, done in under two hours at ten runs at once.

## What did not

- The product serves through a development server (`http.server`).
- Its `start.sh` gave no `DATA_DIR` default; the release added the packs' default.
- Ten interface-contract lines were not checked at release; one locked test was moved under dispute.
- Handoff 0.875.

## Added value

A clean change to an existing product, with a full-strength suite.
