# tasks-api-change (ARM 88), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arm C on (`FINDINGS_CLOSE_ON_A_FAILING_CHECK`),
arms A, D and E off, LF.2338 on. Ran beside four or five other runs (10:08-12:16 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-71bf0d64 | 15/15 | 7/7 | 0.833 (0.833) | 1.0 (suite 45 passed / 0 failed) | 121 min |

## What happened

- **A clean change delivery:** full hidden marks, every edge held, verdict honest, no gap between visible and hidden.
  Handoff 0.875: no CI file.
- **One release note was the contract's own wording, not a product fault.** Its AC-5 line for the test command gave
  as the expected standard output a sentence describing where unittest prints its summary ("unittest's own summary on
  stderr (e.g. 'OK'); run from the repository root ..."), so the release check read the product as not keeping the
  contract. It cost nothing; it is one more case of a prose expectation in a contract line (filed among the 12-16
  items, plan 3.00 item 36: HTTP/page contract lines).
- **Arm C:** no firing signal was recorded for this run; LF.2338 was not reached (no unit test failed beside a green
  suite).
