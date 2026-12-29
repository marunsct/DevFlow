# notes-api-falcon (ARM 205), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:20 to 16:39 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-falcon, run-39773948 | C, E | 9/9 | 8/8 | 9/9 | 0.167 (0.417), 12 of 12 conclusive | 1.0 | delivered with known defects | 198 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- The locked suite is weak: acceptance mutation 0.167 against a 5-run mean of 0.667. It was locked with six review
  notes open (refusals checked by status only, the health body never read, no 404 branch exercised).
- The sprint was re-planned three times and accepted at an escalation (DR-14). A code-review major stayed open: the
  body refusal is missing from a second copy of the HTTP tier (`notes_api/main.py`, beside `app.py`) that the
  tooling imports. The scorer counts 14 defects left open (5-run mean 4.6).
- The product serves through `wsgiref.simple_server`, a development server.
- LF.2338 rewrote one unit test file beside the green suite, kept; 1 unit test was set aside at release.
- The release found the product's `.venv` built for another interpreter and rebuilt it from its requirements.

## Filed

Nothing new: the shape is item 58 (accepted at an escalation) and item 49 (the edge probe's findings, which
drove the escalation).
