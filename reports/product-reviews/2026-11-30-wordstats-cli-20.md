# Product review: wordstats-cli 20 (11-30)

run-2e76d591-2490-4ede-8bcc-fb3224b4a944. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, the owner's thorough run live beside it. 14:55 to about 15:45 JST. One version throughout (686cf7a).

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 6/6 |
| Verdict | delivered; locked suite 56 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.5 over 2 conclusive changes (thin); 1.0 with the unit tests |
| Release | completed with 15 gaps, none blocking |
| Time | 46 min wall; model busy 95% |
| Model | 127 calls, 293k output tokens (57% reasoning), 3.3M input |

## What went wrong or cost time
- The suite was locked with seven review findings open, most saying a test checks too little.
- A design contradiction about "word mode" shipped as left open.
- Failed tool calls 2.9% against a mean of 1.3%; repeat reads 12% against 7%.
- A unit test had its assertions reversed and was fixed in one round.

## To add or improve
1. Findings that a test checks too little are left open at the lock for most of them; measure whether one
   strengthening pass for the highest of them changes what the suite catches.
