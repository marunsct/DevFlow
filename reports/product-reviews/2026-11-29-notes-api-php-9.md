# Product review: notes-api-php 9 (11-29)

run-48e4a173-c985-46d9-84cb-06f9f00e4950. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 07:25 to 09:07 JST. Mixed versions: deploys into it at 07:43 and 08:17.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | delivered; locked suite 28 passed, 0 failed |
| Mutation check | 0.33 over 12 conclusive changes |
| Release | completed with 15 gaps |
| Time | 102 min wall (97 working); model busy 78% |
| Model | 178 calls, 503k output tokens (76% reasoning), 4.6M input (55% from cache) |

## What went wrong or cost time
- The mutation score of 0.33 was checked afterwards: none of the 8 surviving changes was a behaviour a user would
  notice (5 file I/O failure checks, 2 checks of the product's own stored data, 1 folder creation).
- The product did not start through the first plan; the response helper returned the number of bytes written.
- Five pieces of adopted specialist advice shipped unbuilt; two of them say the code does something the brief does
  not ask (sorting, refusing non-integer ids).
- A design contradiction on list order was left open at the escalation.

## To add or improve
1. Adopted advice that contradicts the brief should be dropped, not listed as unbuilt.
