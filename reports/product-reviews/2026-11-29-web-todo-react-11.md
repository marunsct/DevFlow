# Product review: web-todo-react 11 (11-29)

run-90a5e2b0-bbc4-400e-a394-d950b0398062. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. Finished and scored 11-29, 11:14 JST. A deploy paused it for 4 minutes.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 10/10 |
| Brief's edges | 6/6 |
| Verdict | delivered; locked suite 17 passed, 0 failed; handoff 1.0 |
| Release | completed with 5 gaps |
| Time | 111 min wall (107 working); model busy 76%, tools 3%, neither 21% |
| Model | 252 calls, 492k output tokens (66% reasoning), 6.9M input (57% from cache); 1 runaway reply |

## What went wrong or cost time
- One styling defect (the stylesheets and the markup disagree) was raised in rounds 0 and 2 and left unverified
  after two rewrites.
- 7 test rounds and 11 fix stages; checking and fixing took 36 of the 85 model minutes.
- Four interface lines name several controls at once, follow none of the contract's three forms and were not
  checked at release. The design review left this open.
- 23 minutes idle: starting the acceptance run (22 starts, 7 min) and the page check (3 min) lead.

## To add or improve
1. Refuse or split an interface line that names several controls when the contract is written, so each is checked.
2. Reuse a started product between acceptance runs on unchanged code, if the step times keep showing it.
