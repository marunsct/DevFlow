# isbn-lib (ARM 219), 2026-12-28

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 13:20 to 17:24
12-28 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| isbn-lib, run-17f5aaba | A, C | 9/9 | 6/6 | 7/7 | 1.0 (1.0) | 1.0 | delivered with known defects | 244 min |

## What happened

- The product passes every hidden, quality and capability test, and the locked suite caught all 12 deliberate
  changes.
- **The run's own interface contract was wrong, and the suite followed the brief.** The specification gave
  `isbn.is_valid("030640615X") -> True`, which the brief's weighting makes False.
  - The acceptance reviewer refused the suite over this contradiction for several rounds. The suite was locked
    between 15:37 and 15:52 JST, after the fifth authoring round, with the contradiction still open.
  - At release the harness recorded that the specification's example disagrees with the brief and that the product
    follows the brief. It also listed two contract lines the product does not keep: the `pytest` line, and
    `to_isbn10("156882253x")`, which raises "invalid ISBN".
- LF.2338 fired: it rewrote failing unit test files on their own beside a green suite, kept 1 and put 2 back. 5
  unit tests were set aside as skipped at release, not raised as defects.
- Arm A (LF.2347) offered nothing. The locked suite already scored 1.0 over 10 conclusive changes.
- AC-6 ("no display and no running server") shipped deferred, because no test can observe it.
- The scorer flags four regressions: the tool failure rate, the redundant read rate, the identical call rate and
  the prefill to decode ratio (8.1 against a 5-run mean of 3.7).

## Filed

- Plan §3.00 item 54: a specification example that contradicts the brief goes back to the specification, not round
  after round to the acceptance author, who cannot change it.
