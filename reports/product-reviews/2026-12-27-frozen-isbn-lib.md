# isbn-lib (ARM 284), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 18:08 JST,
completed 19:49 JST, with six runs sharing the model.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-03577141 | E | 9/9 | 6/6 | 7/7 | 0.917 over 12 (1.0) | 1.0 | delivered_with_known_defects | 100.2 min |

## What worked

- Full marks on every hidden set, handoff 1.0, no silent loss, false acceptance or false alarm.
- The locked suite killed 11 of 12 conclusive mutants (all 12 with the unit tests), with arm A off.
- Few gaps: two intake assumptions and one known defect.

## What did not

- The known defect: a security-review finding on `_digits` in `isbn.py` (recorded major, filtered to medium) was still
  open at release. It cost no hidden test.
- LF.2338 fired once and its rewrite was put back.
- Redundant reads 0.215 (5-run mean 0.052) and tool failures 0.044 (mean 0.009).

## Filed

Nothing new.
