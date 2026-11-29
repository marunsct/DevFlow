# Product review: fullstack-bookmarks 20 (11-29)

run-c19ff62c-16de-4918-9e8a-c6d9f64c0068. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, a second run live beside it. 11:14 to about 12:35 JST. One version throughout (e5cd915).

## Score
| Measure | Result |
|---|---|
| Hidden tests | 8/8 |
| Brief's edges | 7/7 |
| Verdict | delivered with cuts; locked suite 23 passed, 0 failed; handoff 0.875 |
| Mutation check | 0.75 over 12 conclusive changes of 13 tried; 0.83 with the unit tests |
| Release | completed with 9 gaps |
| Time | 81 min wall; model busy 85%, neither 11% |
| Model | 216 calls, 422k output tokens (67% reasoning), 6.7M input (65% from cache) |

## What went well
- The last run of this brief shipped 28 failing unit tests; this one ships one, the first run on LF.1727-1729.

## What went wrong or cost time
- The failing unit test was written by a fix round: it searches the page script's source text with a pattern for a
  comment and layout that are not there, instead of testing behaviour.
- A `test-debug-data` folder left by a debugging session ships in the product (the one handoff mark lost).
- One interface line (`AC-9 page / listbox`) follows none of the contract's forms and went unchecked.
- AC-14 (the start script) ships deferred as unproven; one locked test was reclassified under dispute.

## To add or improve
1. Refuse a unit test that only reads the product's source text.
2. Remove or refuse data folders a stage creates while debugging, before release.
