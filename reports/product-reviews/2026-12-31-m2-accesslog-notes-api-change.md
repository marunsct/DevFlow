# accesslog-cli and notes-api-change (Measure run 2, queue lines 34 and 35), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). notes-api-change: both arms off, 05:22 to
about 06:45 JST. accesslog-cli: LF.2338 and the two-rounds stop both on, 05:52 to about 06:45 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| accesslog-cli, run-ef838398 | 9/9 | 4/4 | 7/7 | 1.0, 4 of 4 (thin) | 1.0 | delivered, honest | 35 min (25 / 11) | 5 | 5 / 1 / 4 |
| notes-api-change, run-fe50d42f | 14/14 | 8/8 | - | 0.333 (0.333), 12 of 12 | 0.875 (no CI file) | delivered with known defects, honest | 80 min (57 / 23) | 5 | 12 / 0 / 13 |

## What happened

- accesslog-cli: full marks in 35 active minutes. Its AC-9 ("automated tests demonstrate each of the above by passing or
  failing on their own") was red in round 1 and passed by release. So the M2.10 pattern (a criterion about the suite itself)
  did not cost this run. Only 4 mutations were conclusive, too few to compare. The redundant-read rate was 0.18, against a
  mean of 0.079.
- notes-api-change: full marks on all 14 hidden tests of the change, and the locked suite was green. But 13 defects were left
  open (5-run mean 0.4) and none was fixed. Tag order (AC-9) and the tag filter (AC-10) were red at round 2; the locked suite was green at
  release. The mutation score fell to 0.333, against a mean of 0.9. The handoff lacks a CI file (0.875). The
  release says 27 things it did not prove.

## Features to improve

- notes-api-change: a change run that closes no defect it raised, yet ships green, is worth a look in the Fix batch. Were the
  13 open defects stale, already met by the time of release? Filed as a note, not yet a defect: one run.
