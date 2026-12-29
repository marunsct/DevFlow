# notes-api-change (ARM 74), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 18:50 to 20:31 JST, whole on
30c00827 (LF.2381), not mixed. Started in the slot of the tasks-api-change run that could not resume (plan item 60).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-change, run-db6d8e5c | none | 14/14 | 8/8 | - | 0.917 (0.917) | 0.875 (no CI file) | delivered | 101 min |

## What happened

- 101 active minutes, none paused. One defect raised and fixed; one fix reverted, which the scorer flags (5-run mean 0).
- Design review raised a [major]: matching every route on the path part changes what existing requests with a query
  string answer, on routes the brief does not name. DR-14 settled it. The security specialist's SR-5 (the sprint's own
  suite still asserted the old behaviour for a query string on `/health`) was adopted and still not built after its
  one send-back.
- All four arms off: this is the queue's all-off line for the family.

## The product as it stood

- Every hidden and quality test passes; verdict honesty `ok`, no silent loss, false acceptance or false alarm.
- The locked suite caught 11 of 12 changes. Six gaps were named at lock and left open, among them refusal tests that
  accept any 400 or 422 with any `error` text, filter tests that compare sets and never counts, and no test that
  reorders tags on PUT. Eleven contract lines were not checked at release.
- It serves through `http.server`, a development server; the release says so.
- Against the 12-28 run (C, D, E: 14/14, 8/8, 0.917 (0.917), 227 min, delivered with known defects): the same marks
  and suite strength in under half the time, and a clean verdict.

## What follows

- Nothing new to file.
