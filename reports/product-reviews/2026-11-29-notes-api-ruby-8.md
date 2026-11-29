# Product review: notes-api-ruby 8 (11-29)

run-9467eea2-1482-4790-a439-3f1ed102ce38. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. Finished and scored 11-29, about 12:30 to 12:50 JST. Mixed versions: one
deploy into it at 11:05.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 |
| Brief's edges | 8/8 |
| Verdict | not deliverable; locked suite 33 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.60 over 10 conclusive changes (5-run mean 0.80); 0.90 with the unit tests |
| Release | completed with 6 gaps |
| Time | 108 min wall; model busy 82%, neither 16% |
| Model | 227 calls, 509k output tokens (63% reasoning), 7.5M input (63% from cache) |

## What went wrong or cost time
- Not deliverable for one reason: the shipped web server `puma` 6.6.1 carries two high advisories, fixed in 7.2.1.
  The version comes from the harness's own Sinatra pack (`~> 6.5`), so no run on this pack can deliver.
- A specialist asked for a default port in `start.sh` (from the specification, not the brief). The file is one the
  harness keeps, so no work order could change it. It was raised by two reviews, caused a revision attempt, added a
  unit test that then failed, and shipped as "not built".
- Failed tool calls 4.7% against a 5-run mean of 1.5%: four were a `Gemfile` read under an invented prefix (fixed by
  LF.1730, not yet deployed).
- Idle 18 minutes: starting the acceptance run took 10.5 of them.

## To add or improve
1. Move the Sinatra pack off the vulnerable server version.
2. Never adopt advice that asks to change a file the harness keeps; either the pack provides it or it is declined.
