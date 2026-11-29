# Product review: notes-api-rust 7 (11-29)

run-50f90464-1dda-4d57-ab81-64503fcc6d2a. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 13:40 to 14:46 JST. Mixed versions: one deploy into it at 14:30.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 23 passed, 0 failed; handoff 1.0 |
| Mutation check | 1.0 over 5 conclusive changes (thin) |
| Release | completed with 6 gaps, none blocking; accepted at an escalation |
| Time | 66 min wall; model busy 67%, neither 32% |
| Model | 108 calls, 328k output tokens (61% reasoning), 2.0M input (49% from cache) |

## What went wrong or cost time
- The first build did not compile: a module imported before it was declared, then a private field.
- Writes sent at the same moment were not each kept; the release probe's finding took three rounds and one re-plan.
- The project's own unit tests ship not compiling (a value moved out of a JSON index, error E0507).
- The design called the application function with an argument the stack's scaffold does not take (settled at review).
- 21 minutes idle, 13 of them waiting for the product to compile and start for acceptance runs.

## To add or improve
1. A unit test file that does not compile should not ship: repair it or set it aside by name before release.
2. Build the product before the acceptance run's start wait, or reuse the build, so each start does not wait on it.
3. The toolchain's end of support listed here is addressed by the Rust 1.100.1 image (LF.1768), not yet deployed.
