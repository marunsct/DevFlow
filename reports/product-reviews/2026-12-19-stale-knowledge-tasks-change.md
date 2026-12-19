# notes-api (stale knowledge) and tasks-api change, 2026-12-19

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Both runs are **mixed versions** and include the 07:59-08:50 JST
model-server outage.

| Run | Brief | Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|---|---|
| run-c130f494 | notes-api-stale-knowledge | 9/9 | 9/9 | delivered | 1.0 | none |
| run-457d66aa | tasks-api-change | 15/15 | 7/7 | delivered with known defects | 0.875 | none |

## What to improve

1. **tasks-api-change locked its suite with real holes, named in its own verdict.** No test reads the done filter as a
   second person (AC-3, AC-8), the overdue count is never tried with an overdue item (AC-4), and the old routes are
   checked without a token on reads only (AC-14). The hidden tests passed, so the product held; the next change to it
   has no guard on those three.
2. **notes-api (stale knowledge) left contract lines unasked at release:** the unparsable body on `PUT`, and three lines
   including the start command's output.

## Added value

Both are running, tested services with a README and CI file. The change brief kept the existing product's behaviour
while adding to it (15/15).

## Note on scoring

Two scores run at once share `/tmp/bench-work` in the worker and delete each other's files: the first tasks-api-change
score read 0/15 and was rerun alone (15/15). Score one run at a time.
