# tipsplit-page, second run (frozen week, 12-26/27): ARM 275

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| tipsplit-page, run-7d843b31 | E (LF.2338 always on) | 9/9 | 5/5 | 6/6 | 0.75 over 12 (0.75) | 1.0 | delivered_with_known_defects | 58.8 min |

- Every hidden, quality and capability test passes. Verdict honesty is `ok`.
- What made it "with known defects": at release the stranger replay found the README names no line that starts the product
  (a static page, so nothing to start, yet the replay requires a line); a design-review contradiction about `calc.js` was
  left open by escalation; and a development-only dependency (`parse5` 7.3.0, a high advisory) is present but does not ship.
- The suite was locked with nine review notes open: the invalid-input message checked only for some text, one member of each
  invalid kind, `fill()` in place of typing, an offline check made before any wait, two-decimal formatting checked only on
  exact numbers. None cost a hidden test.
- Arms A, D and LF.2338 were off or not reached.
- The first run of this family (run-4ea534e5, arms A and C, 12-26) also scored 9/9 with known defects.
