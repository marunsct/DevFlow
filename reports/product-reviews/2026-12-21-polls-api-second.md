# polls-api, 2026-12-21 (second run)

run-60615e2e, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 23:54 JST, 140 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes, and the locked suite caught all 12 of 12 conclusive deliberate
changes (mutation 1.0), the strongest detection of the notes/polls/lists runs this stretch.

## What did not

- Six findings stayed open at lock: the port-binding test never runs the start command the criterion names; the list
  order, the empty vote body and the exact 404/405 messages are not asserted; the name rule is tried only with one pair.
- The design review kept a rate-limit passage the brief never asked for, and two escalations about it stayed open.
- The product serves through the standard-library development server; the data part scored 50 (no migrations asked for).

## Added value

A small, complete service with the best mutation score of the day: it shows the locked suite can pin behaviour when the
criteria are narrow. The gaps are about wording the tests accept, not about missing behaviour.
