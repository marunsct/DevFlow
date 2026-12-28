# recipescale-cli (ARM 195), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:18 to 16:07
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| recipescale-cli, run-e14203ae | D, E | 9/9 | 4/4 | 5/5 | 0.5 (0.833) | 1.0 | delivered | 169 min |

## What happened

- The product passes every hidden, quality and capability test, and the run delivered.
- 8 locked tests were reclassified under dispute, among them the brief's own scaling examples (AC-1) and the three
  quantity forms (AC-2). Since all hidden tests pass, the disputes did not hide a broken product.
- Arm D (LF.2349) checked 1 test file as it was written. It sent it back once, and the file was fixed at writing.
- Of the 7 changes the scorer tried, 6 were conclusive. The locked suite caught 3 of the 6, and the suite with the
  project's own unit tests caught 5. The release check named two changes in `recipescale/cli.py` that the locked suite
  did not notice (line 84 `or` to `and`, line 54 `True` to `False`).
- The scorer flags three regressions: defects left open (7 against a 5-run mean of 0.8), the identical call rate,
  and the prefill to decode ratio.

## Filed

Nothing new.
