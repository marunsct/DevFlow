# tasks-api, 2026-12-22 (fourth run)

run-adc3af44, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, LF.2338 off (started before it was on for every run).
Finished 19:07 JST, 166 active minutes (wall 167). Mixed versions (the 16:41 deploy).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 7/7 | all present | none |

## What worked

Every hidden and quality test passes. Verdict "delivered with cuts".

## What did not

- **Two escalations over one locked test that no product could pass.** The test sends `Authorization: Bearer ` with an
  empty token. The HTTP client refuses a header value ending in a space before anything is sent, so the request never
  reaches the product.
  - The fixer said so twice and even searched the web for the client's error.
  - The run's dispute path finally reclassified the test, but only after both escalations.
  - Filed as a general case: a locked test that fails inside the test client, before any request is sent, is a test
    fault, not a product defect.
- 9 defects were left open (recent mean 4) and one fix was reverted.
- Five design-review "opposite things" findings were escalated. They are restatements, as in the notes-api-ruby run today.
- The locked suite caught 5 of 12 deliberate changes (0.42). One unit test was set aside at release.
- 167 minutes, the longest run today.

## Added value

A correct product, slowed by a locked test that cannot run. That is a test fault the harness could recognise from the
client's own error.
