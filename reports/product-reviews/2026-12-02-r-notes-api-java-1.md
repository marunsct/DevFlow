# Product review: R notes-api-java 1 (12-02, re-run after the Measure batch)

run-b488a565-e875-42bb-93bf-d8e4c883cc35. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness c44e388 (LF.1503-1893 deployed). 03:12 to about 05:20 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 9/9 (batch round 1: 9/9; round 2: 0/9, the service never started) |
| Brief's edges | 7/8: malformed JSON is not refused cleanly (`test_malformed_json_is_refused_not_a_server_error`) |
| Verdict | delivered, with no mention of the lost edge; locked suite 17 passed, 0 failed; handoff 1.0 |
| Mutation check | 0.73 over 11 conclusive changes (0.82 with the unit tests) |
| Release | completed with 8 gaps |
| Time | 128 min wall (round 1: 157 min) |

## What went wrong or cost time
- The service started this time (LF.1892 and LF.1893 deployed); the first test rounds passed 2 of 18 criteria and
  all 18 by 04:09. Request bodies it could not read cost the early rounds.
- A brief edge was lost without a mention: the verdict says delivered, and nothing in the release gaps names it.
