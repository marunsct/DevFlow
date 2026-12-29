# splitbill-cli (ARM 144), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. Ran 20:32 to 22:06 JST, whole on 30c00827
(LF.2381), not mixed.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-3759a0a2 | C | 10/10 | **3/4** | **6/7** | 0.667 (0.75) | 0.833 | delivered with cuts (**silent loss**) | 94 min |

## What happened

- **Silent loss, the same two rounding tests lost in earlier splitbill runs this week.** A share that does not divide evenly:
  anna paid 100 for three and is owed 66.67; the product answers 66.66. Balances over many payments are not exact shares
  rounded once (anna -264.23 where -264.13 is due). The brief: each balance is "what they paid minus their share of
  everything ... rounded to cents", so the rounding comes once, at the balance.
- One locked test (AC-5, blank lines and `#` lines ignored) was reclassified under dispute, the cut. The sprint went to
  an escalation (DR-20), accepted with every locked test passing. Two unit tests were set aside at release.
- The scorer flagged five regressions: mutation 0.667 (mean 0.833), handoff 0.833 (mean 1), redundant reads 0.111
  (mean 0.037), identical calls 0.026 (mean 0.017), fixes reverted 2 (mean 0.2).

## The product as it stood

- Every hidden test passes. The locked suite caught 8 of 12 changes (9 with the unit tests). The release check could
  not run the product on a sample file (`split <file>` exited 1 there), so three contract lines and the byte-order-mark
  check went unchecked.
- Against the 12-28 run (A, C, D: 10/10, 3/4, 5/7, 1.0, 251 min, silent loss): the same quality loss, one capability
  test fewer lost, a weaker suite, in under half the time.

## What follows

- Plan item 45, the fifth splitbill run this week to lose these tests. After the week: check whether any locked test
  holds "rounded once" (item 45 asks the same).
