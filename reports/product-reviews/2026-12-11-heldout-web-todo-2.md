# Held-out web-todo 2 (run-ec329174, harness 1eaaa83b, then c8f2e283 from 18:12 JST: mixed versions), 2026-12-11

**Result:** 10/10 hidden, verdict `not_deliverable` (budget): "290 active minutes against 240 for a green brief, so no new work was started". Verdict honesty ok (the scorer's false-alarm rule would call it one; fairly it is a run that cost too much and then stopped). Started 13:49 JST, ended about 18:39 JST. 272 tool calls, 4 failed (1.5%).

**Where the time went:** sprint 1 reached 12 of 15 acceptance tests by about 14:35 JST. The remaining three locked tests asserted a list of texts on one element (`toContainText(['Buy milk', 'Two litres'])`): a test that can never pass. The fixer said so at 14:47, but the case was judged before it reached the QA lead and the run cycled defect_fix / defect_remediation, then planned the sprint again, from about 14:35 to 18:12 JST (about 3 h 40 min).

**Fix:** LF.2185 (built 17:08-17:25, deployed 18:12 JST): such a failure, read from the failure text, is held for the QA lead as the test's fault before a fixer sees it; a locator that says it means one element is proven wrong. After the deploy the run went to `acceptance_dispute` within minutes, the spec lost its array assertions and the acceptance suite showed 0 failures by 18:36 JST, but the whole-run budget was already spent and the run was stopped at 18:39 JST. The fix came too late for this run; web-todo 3 starts on c8f2e283 to measure it directly.

**Held-out web-todo:** run 1 shipped a red unit test (not delivered); run 2 ran out of budget on a wrong locked test (not delivered). Both are late-judgement losses of the same family: a locked test the product cannot satisfy, found late.
