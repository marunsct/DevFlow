# medium-1 whole, second run (Measure run 2, capability lane), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). `MEDIUM_BRIEF_AS_CHAINED_PARTS` off
(`RUN_NAME="CAP medium-1 whole"`). 01:31-08:4x JST, not paused.

| Run | Hidden | Quality | Mutation | Verdict | Active | Rounds | Defects raised / fixed / open | Locked suite |
|---|---|---|---|---|---|---|---|---|
| medium-1 whole, run-4e700be4 | 17/17 | 6/6 | not measured (stopped, see below) | delivered with known defects, honest | 420 min | 15 | 18 / 7 / 14 | 92 passed / 1 failed |

## What happened

- Every hidden test passes. The first medium-1 whole run of Measure run 2 was also 17/17, so the whole build keeps full
  marks. Both medium-1 chains stopped one part short (7/17 and 16/17 against the whole brief).
- The cost is 420 active minutes over 15 rounds. One unit test (`unknown_page.status_code == 200`, answered 404) stayed
  open for three rounds and was then fixed. AC-7 (filters combine) shipped deferred: it could not be made to pass
  after fixes and re-planning, and its locked test, with AC-32's, was reclassified under dispute. The product passes
  the hidden filter tests.
- Dependency notes, matching the ones already filed: the brief names PostgreSQL but no driver is in the dependency
  files, and the dev-only `parse5` 7.3.0 and `tinypool` 1.1.1 carry known advisories (pin them in the JS test stack,
  already on the after-run list).
- Mutation was stopped by me at 09:09 JST. Each mutant ran the full browser acceptance suite in a new sandbox, the
  Docker VM fell to 456 MB and 724 MB (critical twice), sandboxes were killed at about 1.1 GB, and the RAM guard paused
  a live run. A failed mutation step does not stop the score, so the KPI record was written.

## Features to improve

- Mutation on medium page products needs a memory bound (one sandbox at a time, or the page suite run once per
  mutant in the same sandbox) before it runs beside live runs. Add it to M2.5.
