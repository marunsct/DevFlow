# tipsplit-page (ARM 160), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran with five runs
at once (23:54 12-25 to 01:06 12-26 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| tipsplit-page, run-4ea534e5 | A, C | 9/9 | 5/5 | 6/6 | 1.0 over 1, thin (1.0) | 1.0 | delivered with known defects | 72 min |

## What worked

- Full marks on every hidden set in 72 minutes; the locked suite ended 11 passed, 0 failed. No KPI was past 1.5x
  its 5-run mean.

## What did not

- The verdict names one known defect: at release the page broke its interface contract for AC-9 (a text box on
  `/index.html`). The hidden tests did not catch it. Only one of the two mutations was conclusive, so the
  mutation score is too thin to compare.
- Arm A (strengthener) fired but offered nothing over 2 tries. LF.2338 and arm D were not reached.
