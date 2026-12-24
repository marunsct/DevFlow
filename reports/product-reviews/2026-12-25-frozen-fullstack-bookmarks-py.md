# fullstack-bookmarks-py (ARM 257), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(21:58 12-24 to 00:27 12-25 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| fullstack-bookmarks-py, run-1b5fc47f | A, C, D | 8/8 | 7/7 | 7/7 | 0.333 (0.417) | 0.75 | 149 min, **failed** |

The week's other two: ARM 1 (A, E) 8/8, 7/7, 7/7, mutation 0.75; ARM 49 (C, D) 8/8, 7/7, 7/7, 0.25 (0.667), 264 min,
failed on the budget.

## What failed

- **The run failed on a model server's refusal, not on its product.** In its second acceptance-writing stage the
  writer read a failed test's screenshot (`test-results/evidence/.../test-failed-2.png`); `read_file` gave the model the
  picture, and the server, which takes no images, answered `400 - images need a server started with --mmproj`. That
  wording was not among the image refusals the harness reads, so the request was not sent again without the picture;
  six calls failed in eight seconds and the run ended. Fixed as LF.2374 (plan item 32), held for after the week.
- At that point the locked suite stood at 18 passed and 1 failed (the test of a bookmark kept after the page is closed
  and opened again), the one the writer was examining.

## What worked

- The product passes every hidden, quality and capability test; with the image read as refused, the stage would have
  gone on with the picture taken out.

## What did not

- Mutation 0.333 (4 of 12 conclusive changes caught), the second weak suite in three bookmarks-py runs this week.
- Handoff 0.75: no CI file, and data shipped with the product; the run stopped before its release could settle either.

## Added value

The second of the week's three bookmarks-py runs to fail with a correct product, this time on a refusal wording,
not the clock.
