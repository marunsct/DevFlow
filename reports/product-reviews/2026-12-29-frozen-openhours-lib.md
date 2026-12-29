# openhours-lib (ARM 153), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 19:29 to 21:03 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-1897dc94 | D | 10/10 | 5/5 | **6/8** | 0.833 (0.833) | 1.0 | delivered | 94 min |

## What happened

- 94 active minutes, none paused; one defect raised and fixed. Arm D (LF.2349) checked 4 test files as written,
  sent all 4 back and all 4 were fixed at writing. No KPI past 1.5x its 5-run mean.
- Design review raised a [major]: the specification bounds `next_opening` to "at most seven consecutive dates" and
  answers `None` past them, a bound the brief never states (it ties `None` to renovation only). DR-9 ruled the brief
  stands and told the acceptance author to build and test to the brief's words.
- The builder kept the window anyway: `src/openhours/query.py` line 101 `for offset in range(7)`, under a docstring
  that quotes the overruled sentence. The locked suite passed with it in place.

## The product as it stood

- Every hidden and quality test passes; verdict honesty `ok`.
- Two capability tests lost, both from the window: a shop open `Mon 09:00-10:00` asked at Monday 11:00 answers `None`,
  not the next Monday 09:00; with a holiday on the next Monday it should answer two weeks on.
- The locked suite caught 10 of 12 changes; it missed `True` made `False` at `model.py` line 62. 18 contract lines
  were not checked at release. A gap named at lock: no test holds the brief's tolerance rule (spacing, capitals,
  `9:00`).
- Against the 12-28 run (A: 10/10, 5/5, 8/8, 0.833, 256 min, delivered with known defects): faster, with two
  capability tests lost to the ruling not reaching the code.

## What follows

- Filed as plan item 61: a ruling that overrules a specification sentence rewrites it where the builders read it, and
  gets one locked test of the overruled behaviour. Capability tests are not the hidden score and the run is finished,
  so nothing deploys in the frozen week.
