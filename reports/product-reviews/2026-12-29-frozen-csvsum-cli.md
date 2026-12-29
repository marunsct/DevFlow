# csvsum-cli (ARM 293), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 18:49 to 20:39 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| csvsum-cli, run-a5169fee | A, C, D | 9/9 | **5/6** | 6/6 | 0.833 (0.833) | 1.0 | delivered with known defects | 109 min |

## What happened

- **Silent loss.** The brief: a file that doesn't exist "or can't be read as CSV" gets "a short error message and a
  non-zero exit code". The product opens every file with `errors="replace"` (`csvsum/summarize.py` line 100, there
  since the first build), so a PNG named `picture.csv` is summarised as "3 rows" and exits 0. Its
  `except UnicodeDecodeError` in `cli.py` can never fire. This quality test passed in every one of the 40 or so
  csvsum-cli runs scored before this one.
- No locked test sent a file that is not text. A gap named at lock said the AC-8 failure tests check only that stderr
  is one line naming the path. Added to plan item 58 as its second case: a test of "refuse X" sends X.
- The sprint could not be accepted after its remediation attempts and went to an escalation (DR-17), which left a
  [major] open: most `interface_contract` entries carry the wrong criterion label. The code review after the
  escalation ran and did not catch the decoding.
- Arm A (LF.2347) offered 4 strengthenings and kept all 4, lifting the locked suite from 0.5 to 0.8 before its last
  lock. Arm D checked 2 test files as written and sent both back. LF.2338 rewrote unit-test files 3 times (1 kept).
- The scorer flagged quality 0.833 (5-run mean 1) and redundant-read rate 0.078 (mean 0.044) as regressions.

## The product as it stood

- Every hidden and capability test passes. `--help` lacks the examples AC-1 promised (named at release); 21 contract
  lines were not checked at release.
- Against the 12-28 02:27 run (A, C: 9/9, 6/6, 6/6, 0.917 (1.0), 239 min, delivered): faster, with one quality loss its
  release did not name.

## What follows

- Plan item 58, second case. Nothing to deploy in the frozen week: the loss is the model's, and the fix (send the
  refused input itself) is a prompt and probe change to measure after the week.
