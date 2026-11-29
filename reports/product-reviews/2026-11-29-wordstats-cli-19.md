# Product review: wordstats-cli 19 (11-29)

run-3dc0bf80-ed6e-41af-bffa-85d9cf24a46b. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 12:41 to about 13:39 JST. Mixed versions: one deploy into it at 13:35.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 6/6 |
| Verdict | delivered; locked suite 36 passed, 0 failed; handoff 1.0 |
| Mutation check | 1.0 over 3 conclusive changes (thin) |
| Release | completed with 8 gaps, none blocking |
| Time | 55 min wall (53 working); model busy 93% |
| Model | 127 calls, 328k output tokens (63% reasoning), 3.0M input (53% from cache) |

## What went wrong or cost time
- The command lines of the interface contract went unchecked at release (6 lines): the probe runs the product's
  command under the testing role's allowed commands and is refused, and lines with placeholders are skipped.
- A wrong expected character count in the specification was ruled on, yet the design review's finding about it
  still ships as left open.
- The entry point did not pass its arguments, failing 10 tests until one fix.
- Repeat reads 13% against a 5-run mean of 7%.

## To add or improve
1. Probe command-line contract lines through the product's own entry point.
2. Close a design finding once the ruling it asked for is applied.
