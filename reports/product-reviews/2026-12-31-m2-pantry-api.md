# pantry-api (Measure run 2, queue line 20), 2026-12-30/31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: the two-rounds stop on, LF.2338 off.
Ran 22:54 to 00:24 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| pantry-api, run-48a8c2ca | 10/10 | 6/6 | 8/9 | 0.667 (0.833), 12 of 13 | 1.0 | delivered with known defects, honest | 90 min (61 / 29) | 6 | 9 / 4 / 5 |

## What happened

- Full hidden and quality marks. One capability test is lost under a delivered verdict: the product accepts a quantity that is not a
  whole number. The brief says "a quantity (a whole number ...)", but its refusal list names only "no name, a negative
  quantity or a place we don't have". The locked suite's AC-4 refusal set follows that list, so nothing checked the
  whole-number rule.
- 5 defects were left open, against a 5-run mean of 2.8. They are all notes on the locked suite: a row order the brief
  leaves open, `kept` never tested against duplicate names, and refusals compared against a list that could not change
  anyway. None of them cost a hidden test.
- The identical-call rate was 0.071, against a mean of 0.032. Cached-token share was 0.63.
- One contract line was not checked at release: the 404 on PUT/DELETE for an item that does not exist (the probe sent a
  bare body).

## Features to improve

- Acceptance criteria take refusals from the brief's explicit list. A constraint stated elsewhere in the brief, such
  as a value's type ("a whole number"), does not become a refusal case. This needs a second run before a fix is filed;
  for now it is noted for the Fix batch with the other notes on suite strength.
