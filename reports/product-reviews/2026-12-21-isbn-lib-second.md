# isbn-lib, 2026-12-21 (second run)

run-c533a404, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 00:54 JST, 49 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 479 locked tests pass. The locked suite caught all 12 of
12 conclusive deliberate changes (mutation 1.0). The run took 49 minutes, the fastest of the day; the first run of this
family took 66 and shipped a hard-coded special case, which this run did not.

## What did not

- Six locked tests of the ten-character conversion were set aside as disputed (their expected values were contested), the
  same area where the first run's wrong test example led the product to special-case one input.
- Two of three defects raised were left open; one design-review escalation about import time stayed open.
- Several behaviours the brief leaves open were settled by assumption (a prefix other than 978/979, non-string input,
  other whitespace characters).

## Added value

A clean, fast library with the strongest detection possible on its own changes. The disputed conversion tests are worth
watching: this family's two runs have both stumbled on the same expected values.
