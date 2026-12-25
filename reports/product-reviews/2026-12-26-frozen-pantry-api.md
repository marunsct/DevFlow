# pantry-api (ARM 98), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 03:58 to 05:02
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Wall |
|---|---|---|---|---|---|---|---|---|
| pantry-api, run-03eb02bb | C | 10/10 | 6/6 | 9/9 | 0.111 over 9 (0.667) | 1.0 | delivered | 64 min |

## What worked

- Full marks on every hidden set in 64 minutes. The locked suite ended 14 passed, 0 failed, and the verdict was "delivered".

## What did not

- The locked suite barely tests the product: its mutation score was 0.111 over 9 conclusive changes, against a 5-run mean
  of 0.644. 4 defects were left open, against a mean of 2.2.

## Across tonight's runs

Of the four scored runs tonight with arm A (strengthener) off and a locked suite, three had weak suites:
notes-api-csharp 0.417, fullstack-bookmarks 0.25 and pantry-api 0.111. expenses-api was the exception, at 0.833. On the
two runs where arm A fired with tests to add, it raised the suite's mutation score by its own read: recipescale-cli from
0.6 to 1.0, and tasks-api from 0.3 to 0.8. This is a small sample and the families differ, so the arm read stays with
the full arm analysis after the week.
