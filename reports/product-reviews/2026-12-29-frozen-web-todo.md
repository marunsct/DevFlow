# web-todo (ARM 201), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 08:06 to 11:25 JST
(paused with every other run from 10:11 to 10:28 JST on the owner's word).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| web-todo, run-11071746 | C, E | 10/10 | 6/6 | 6/6 | 0.667 (0.917), 12 of 15 conclusive | 1.0 | delivered | 182 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- LF.2338, arm A and arm D were not reached.
- The suite was locked with seven review notes open on loose assertions (for example a refusal test that compares
  the whole stored string, an error text found anywhere on the page). None cost a hidden test.
- Five contract lines were not checked at release because they appear only once the page has records.
- The scorer flagged one process regression: prefill-to-decode ratio 8.6 against a 5-run mean of 4.4.

## Filed

Nothing new.
