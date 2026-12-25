# wordstats-cli (ARM 167), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arms C and E on, A and D off, LF.2338 on. Ran
beside five other runs (12:15-12:48 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-7fdb8c8f | 8/8 | 6/6 | 1.0 (1.0), 3 conclusive: thin | 1.0 (suite 15 passed / 0 failed) | 32 min |

## What happened

- **Full marks in 32 active minutes**, against 129 and 174 for the two scored wordstats-cli runs of 12-24 (arms A, C, D, E
  and arm A). Arm E sized the specification to the brief here; one run is not a measure of it.
- **The mutation score is thin** (3 conclusive changes of 4 tried), so it is not compared.
- **Notes left open, none costing a test:** a milestone review's major finding (the shipped word pattern differs from the
  specification's and drops non-ASCII letters) was recorded as minor and released open; two suite-review notes (a test
  labelled for the wrong criterion, no test of the JSON form on empty input); three contract lines whose printed text is
  described rather than given were not checked at release (the prose-expectation case of plan 3.00 item 36).
