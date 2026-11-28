# Product review: notes-api-rust 6 (11-28)

run-cc606c4f-f1cf-43c6-81d4-eafbe6e4b57a. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 05:55 to 07:31 JST. Mixed versions: deploys into it at about 07:10.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 (the run before: 0/9) |
| Brief's edges | 8/8 |
| Verdict | delivered; handoff 1.0 |
| Locked suite | 20 passed, 0 failed |
| Mutation check | 11 of 11 caught |
| Release | completed with 8 gaps; accepted at an escalation |
| Time | 96 min wall; model busy 72%, neither 25% |
| Model | 219 calls, 429k output tokens (50% reasoning), 7.05M input (66% from cache) |

## What went wrong or cost time
- Correction (11-29): the release gap saying `tests/integration_test.rs` does not parse was false. cargo built and
  ran the file; a bracket count read the `'` of a lifetime as an opening quote and overruled the grammar check
  (fixed by LF.1685). Three earlier writes of that file were refused for unbalanced brackets.
- Before the dependency fix, a stage spent about 9 minutes on build commands that could not fetch a crate
  (LF.1650-1652).
- The toolchain's Rust 1.85 is past its end of support.

## To add or improve
1. Move the Rust toolchain to a supported line (an image change).
