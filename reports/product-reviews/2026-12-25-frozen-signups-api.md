# signups-api (ARM 274), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at one to ten runs
at once (01:09-04:30 JST), through the night's memory kills; the last run left live.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Active |
|---|---|---|---|---|---|---|---|
| signups-api, run-dcf6dbc3 | A | 10/10 | 6/6 | 10/10 | 0.583 (0.833) | 1.0 | 201 min |

The week's other two: ARM 27 (no arms) 9/10 with a false acceptance, 0.333 (0.833); ARM 66 (all four arms) 10/10, 0.667.

## What worked

- Full marks on every hidden set, locked suite 30/30, handoff 1.0, verdict honest (delivered with known defects).
- Arm A offered 9 tests and kept 8; its own read rose from 0.2 to 1.0 over 10 conclusive changes.

## What did not

- **Arm A's read and the scorer's disagree again:** 1.0 against the scorer's 0.583 on the locked suite
  (`workshop_sign_ups/store.py` line 174 went unnoticed). As with splitbill-cli, arm A's ten-change sample said the
  suite was complete when the scorer's twelve found gaps.
- An escalation left two design findings open (the specification contradicting itself on restart and on the app).

## Added value

A correct service; arm A lifted a near-empty suite (0.2) but not as far as its own sample claimed.
