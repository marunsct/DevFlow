# fullstack-bookmarks-py (ARM 170), 2026-12-25 (second)

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e. Arms D and E on, A and C off, LF.2338 on. Ran
beside four to six other runs (12:29-14:22 JST).

| Run | Hidden | Quality | Mutation (with unit tests) | Visible | Active |
|---|---|---|---|---|---|
| run-09c82c71 | 8/8 | 7/7 | 0.167 (0.417) | 1.0 (suite 24 passed / 0 failed) | 112 min |

## What happened

- **Delivered, where this morning's run of the family failed** (`2026-12-25-frozen-fullstack-bookmarks-py.md`: a
  product at 8/8 ended failed when the model server refused an image in wording the harness did not know, LF.2374).
  No image refusal came up in this run, so it does not show LF.2374 at work.
- **The mutation score fell to 0.167** against a 5-run mean of 0.55 for the family (the scorer marks it a regression):
  the suite passes every hidden test but notices few changes to the code. Arm A, which strengthens the suite before it
  is locked, was off.
- **Arm D:** 2 unit test files checked as written, both sent back and fixed then.
