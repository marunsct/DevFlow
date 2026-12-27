# textkit-lib second run (ARM 289), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 19:50 JST,
completed 22:37 JST. The host rebooted at 21:52; the run resumed on its own at 22:23 and finished from there.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| textkit-lib, run-09fd2b68 | A | 8/8 | 7/7 | 7/7 | 0.833 over 6 (0.833) | 1.0 | delivered_with_cuts | 134.1 min |

## What worked

- Full marks on every hidden set, handoff 1.0, no silent loss, false acceptance or false alarm.
- The product follows the brief's own truncation example where the specification's worked examples disagreed with it
  (DR-11 settled one wrong literal; DR-17 left a second open).
- Two locked tests were reclassified under dispute (`test_ac3_truncate`, `test_ac5_import_textkit`); neither cost a
  hidden test.

## What did not

- The cut: 1 unit test set aside when the CI file's unit test step failed at release.
- Arm A was reached but offered nothing (0.833 before and after). The suite did not notice `False` made `True` in
  `textkit.py`; 8 interface-contract lines were not checked at release; 3 defects left open (5-run mean 1).

## Filed

Nothing new.
